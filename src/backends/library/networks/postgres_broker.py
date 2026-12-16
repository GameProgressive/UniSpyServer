"""Best-effort fan-out. NOTIFY carries only an opaque, unique event ID."""

import threading
from uuid import UUID, uuid4

import psycopg
from psycopg import sql
from sqlalchemy import text
from sqlalchemy.engine import Connection
from sqlalchemy.orm import Session

from backends.library.database.engine import get_engine
from backends.library.database.expiry import prune
from core.broker import BrockerBase


class PostgresBroker(BrockerBase):
    @staticmethod
    def publish_in(db: Session | Connection, topic: str, message: str) -> None:
        """The event and notification commit or roll back together."""
        prune(db, "common.broker_events")
        params = {"topic": topic, "id": str(uuid4()), "payload": message}
        db.execute(
            text("""
            INSERT INTO common.broker_events (id, topic, payload)
            VALUES (:id, :topic, :payload)
        """),
            params,
        )
        db.execute(text("SELECT pg_notify(:topic, :id)"), params)

    def publish_message(self, message: str) -> None:
        with get_engine().begin() as db:
            self.publish_in(db, self._name, message)

    def _connect(self) -> psycopg.Connection:
        conn = psycopg.connect(
            self.url,
            autocommit=True,
            application_name=f"unispy:{self._name}",
            connect_timeout=3,
            keepalives_idle=30,
            keepalives_interval=5,
            keepalives_count=3,
        )
        try:
            conn.execute(sql.SQL("LISTEN {}").format(sql.Identifier(self._name)))
        except psycopg.Error:
            conn.close()
            raise
        return conn

    def subscribe(self) -> None:
        if self.is_started:
            return
        conn = self._connect()
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._listen, args=(conn,), daemon=True)
        self.is_started = True
        self._thread.start()

    def _listen(self, conn: psycopg.Connection) -> None:
        while not self._stop.is_set():
            try:
                if conn.closed:
                    conn = self._connect()
                with conn:
                    while not self._stop.is_set():
                        # Exhaust the generator to release the connection lock before SELECT.
                        for notice in list(conn.notifies(timeout=0.25, stop_after=1)):
                            try:
                                event_id = UUID(notice.payload)
                            except ValueError:
                                continue
                            row = conn.execute(
                                """
                                SELECT payload FROM common.broker_events
                                WHERE id = %s AND topic = %s AND expires_at > clock_timestamp()
                            """,
                                (event_id, self._name),
                            ).fetchone()
                            if row and not self._stop.is_set():
                                try:
                                    self.receive_message(row[0])
                                except Exception as exc:  # noqa: BLE001 - isolate application callbacks
                                    self._logger.error(
                                        f"Broker callback failed: {type(exc).__name__}"
                                    )
            except psycopg.Error as exc:
                self._logger.error(f"PostgreSQL listener: {type(exc).__name__}")
                self._stop.wait(1)
        conn.close()

    def unsubscribe(self) -> None:
        if self.is_started:
            self._stop.set()
            self._thread.join()
            self.is_started = False
