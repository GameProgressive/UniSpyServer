"""Medius connection state shared across stateless gateway workers."""

import hashlib
import time

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from core.contracts.gateway import Request


def token_hash(key: str) -> bytes:
    return hashlib.sha256(key.encode()).digest()


def authenticate(
    db: Session, app_id: int, session_key: str, access_key: str
) -> int | None:
    if not session_key or not access_key:
        return None
    return db.scalar(
        text("""SELECT accountid FROM sce.mas_sessions WHERE token_hash=:token
                AND app_id=:app AND session_key=:key AND expires_at>:now"""),
        {
            "token": token_hash(access_key),
            "app": app_id,
            "key": session_key,
            "now": int(time.time()),
        },
    )


def revoke(db: Session, access_key: str) -> None:
    db.execute(
        text("DELETE FROM sce.mas_sessions WHERE token_hash=:token"),
        {"token": token_hash(access_key)},
    )


class Channel(BaseModel):
    model_config = ConfigDict(
        ser_json_bytes="base64", val_json_bytes="base64", hide_input_in_errors=True
    )

    service: str
    connection_id: str
    client_index: int = 0
    count: int = 1
    version: int = 108
    app_id: int = 0
    session_key: str = Field(default="", repr=False)
    access_key: str = Field(default="", repr=False)
    account_id: int | None = None
    established: bool = False

    def save(self, db: Session) -> None:
        db.execute(
            text("""INSERT INTO sce.medius_connections(service,connection_id,client_index,state)
                 VALUES(:service,:cid,:idx,:state) ON CONFLICT(service,connection_id)
                 DO UPDATE SET state=excluded.state,touched_at=now()"""),
            {
                "service": self.service,
                "cid": self.connection_id,
                "idx": self.client_index,
                "state": self.model_dump_json(),
            },
        )

    def drop(self, db: Session) -> None:
        db.execute(
            text(
                "DELETE FROM sce.medius_connections WHERE service=:service AND connection_id=:cid"
            ),
            {"service": self.service, "cid": self.connection_id},
        )


def load_by_id(db: Session, connection_id: str, service: str) -> Channel | None:
    state = db.scalar(
        text(
            "SELECT state FROM sce.medius_connections WHERE service=:service AND connection_id=:cid"
        ),
        {"service": service, "cid": connection_id},
    )
    return Channel.model_validate_json(state) if state else None


def load(db: Session, request: Request, service: str) -> Channel:
    if not request.connection_id:
        raise ValueError("Missing connection id")
    params = {"service": service, "cid": request.connection_id}
    state = db.scalar(
        text("""UPDATE sce.medius_connections SET touched_at=now()
            WHERE service=:service AND connection_id=:cid RETURNING state"""),
        params,
    )
    if state:
        ch = Channel.model_validate_json(state)
    else:
        # Allocate the first vacant index under a per-service lock. An index is
        # leased until CLOSE, or reclaimed after an abandoned socket times out.
        db.execute(
            text(
                "SELECT pg_advisory_xact_lock(hashtext('sce.medius'),hashtext(:service))"
            ),
            params,
        )
        db.execute(
            text("""DELETE FROM sce.medius_connections WHERE service=:service
                AND touched_at<now()-interval '30 minutes'"""),
            params,
        )
        idx = db.scalar(
            text("""WITH used AS (SELECT client_index AS n FROM sce.medius_connections WHERE service=:service)
                SELECT min(n+1) FROM (SELECT -1 AS n UNION ALL SELECT n FROM used) AS candidate
                WHERE n+1 NOT IN (SELECT n FROM used)"""),
            params,
        )
        if idx is None or idx > 65534:
            raise ValueError("Medius server full")
        ch = Channel(
            connection_id=request.connection_id, service=service, client_index=idx
        )
        ch.save(db)
    if not ch.established:
        ch.count = int(
            db.scalar(
                text(
                    "SELECT count(*) FROM sce.medius_connections WHERE service=:service"
                ),
                params,
            )
            or 1
        )
    return ch
