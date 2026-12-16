"""Best-effort fan-out. NOTIFY carries only an opaque, unique event ID."""

import threading
from uuid import UUID, uuid4

import psycopg
import sqlalchemy as sa
from psycopg import sql
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.engine import Connection
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backends.library.database.protocols.common import CommonBrokerEvents
from core.broker import BrockerBase

from ..database.engine import get_engine
from ..database.expiry import prune


class PostgresBroker(BrockerBase):
    @staticmethod
    def publish_in(db: Session | Connection, topic: str, message: str) -> None:
        """The event and notification commit or roll back together."""
        prune(db, "common.broker_events")
        params = {"topic": topic, "id": str(uuid4()), "payload": message}
        db.execute(
            pg.insert(CommonBrokerEvents)
            .values(
                {
                    "id": sa.bindparam("id"),
                    "topic": sa.bindparam("topic"),
                    "payload": sa.bindparam("payload"),
                }
            )
            .execution_options(dml_strategy="orm"),
            params,
        )
        db.execute(
            sa.select(sa.func.pg_notify(sa.bindparam("topic"), sa.bindparam("id"))),
            params,
        )

    def publish_message(self, message: str) -> None:
        with Session(get_engine()) as db, db.begin():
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
                            with Session(get_engine()) as session:
                                payload = session.scalar(
                                    sa.select(CommonBrokerEvents.payload).where(
                                        CommonBrokerEvents.id == event_id,
                                        CommonBrokerEvents.topic == self._name,
                                        CommonBrokerEvents.expires_at
                                        > sa.func.clock_timestamp(),
                                    )
                                )
                            if payload is not None and not self._stop.is_set():
                                try:
                                    self.receive_message(payload)
                                except Exception as exc:  # noqa: BLE001 - isolate application callbacks
                                    self._logger.error(
                                        f"Broker callback failed: {type(exc).__name__}"
                                    )
            except (psycopg.Error, SQLAlchemyError) as exc:
                self._logger.error(f"PostgreSQL listener: {type(exc).__name__}")
                self._stop.wait(1)
        conn.close()

    def unsubscribe(self) -> None:
        if self.is_started:
            self._stop.set()
            self._thread.join()
            self.is_started = False
