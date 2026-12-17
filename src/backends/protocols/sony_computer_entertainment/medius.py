"""Medius connection state shared across stateless gateway workers."""

import hashlib
import time

import sqlalchemy as sa
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

from backends.library.database.protocols.sony_computer_entertainment import (
    SceMasSessions,
    SceMediusConnections,
)
from core.contracts.gateway import Request


def token_hash(key: str) -> bytes:
    return hashlib.sha256(key.encode()).digest()


def authenticate(
    db: Session, app_id: int, session_key: str, access_key: str
) -> int | None:
    if not session_key or not access_key:
        return None
    return db.scalar(
        sa.select(SceMasSessions.accountid)
        .select_from(SceMasSessions)
        .where(
            sa.and_(
                (SceMasSessions.token_hash == sa.bindparam("token")),
                (SceMasSessions.app_id == sa.bindparam("app")),
                (SceMasSessions.session_key == sa.bindparam("key")),
                (SceMasSessions.expires_at > sa.bindparam("now")),
            )
        ),
        {
            "token": token_hash(access_key),
            "app": app_id,
            "key": session_key,
            "now": int(time.time()),
        },
    )


def revoke(db: Session, access_key: str) -> None:
    db.execute(
        sa.delete(SceMasSessions)
        .where(SceMasSessions.token_hash == sa.bindparam("token"))
        .execution_options(synchronize_session=False),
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
        incoming = pg.insert(SceMediusConnections).values(
            {
                "service": sa.bindparam("service"),
                "connection_id": sa.bindparam("cid"),
                "client_index": sa.bindparam("idx", type_=sa.Integer),
                "state": sa.bindparam("state"),
            }
        )
        db.execute(
            incoming.on_conflict_do_update(
                index_elements=["service", "connection_id"],
                set_={"state": incoming.excluded.state, "touched_at": sa.func.now()},
            ).execution_options(dml_strategy="orm"),
            {
                "service": self.service,
                "cid": self.connection_id,
                "idx": self.client_index,
                "state": self.model_dump_json(),
            },
        )

    def drop(self, db: Session) -> None:
        db.execute(
            sa.delete(SceMediusConnections)
            .where(
                sa.and_(
                    (SceMediusConnections.service == sa.bindparam("service")),
                    (SceMediusConnections.connection_id == sa.bindparam("cid")),
                )
            )
            .execution_options(synchronize_session=False),
            {"service": self.service, "cid": self.connection_id},
        )


def load_by_id(db: Session, connection_id: str, service: str) -> Channel | None:
    state = db.scalar(
        sa.select(SceMediusConnections.state)
        .select_from(SceMediusConnections)
        .where(
            sa.and_(
                (SceMediusConnections.service == sa.bindparam("service")),
                (SceMediusConnections.connection_id == sa.bindparam("cid")),
            )
        ),
        {"service": service, "cid": connection_id},
    )
    return Channel.model_validate_json(state) if state else None


def load(db: Session, request: Request, service: str) -> Channel:
    if not request.connection_id:
        raise ValueError("Missing connection id")
    params = {"service": service, "cid": request.connection_id}
    state = db.scalar(
        sa.update(SceMediusConnections)
        .values({"touched_at": sa.func.now()})
        .where(
            sa.and_(
                (SceMediusConnections.service == params["service"]),
                (SceMediusConnections.connection_id == params["cid"]),
            )
        )
        .returning(SceMediusConnections.state)
        .execution_options(synchronize_session=False)
    )
    if state:
        ch = Channel.model_validate_json(state)
    else:
        # Allocate the first vacant index under a per-service lock. An index is
        # leased until CLOSE, or reclaimed after an abandoned socket times out.
        db.execute(
            sa.select(
                sa.func.pg_advisory_xact_lock(
                    sa.func.hashtext(sa.literal("sce.medius")),
                    sa.func.hashtext(sa.bindparam("service")),
                )
            ),
            params,
        )
        db.execute(
            sa.delete(SceMediusConnections)
            .where(
                sa.and_(
                    (SceMediusConnections.service == sa.bindparam("service")),
                    (
                        SceMediusConnections.touched_at
                        < (
                            sa.func.now()
                            - sa.cast(sa.literal("30 minutes"), pg.INTERVAL)
                        )
                    ),
                )
            )
            .execution_options(synchronize_session=False),
            params,
        )
        used_cte = (
            sa.select(SceMediusConnections.client_index.label("n"))
            .select_from(SceMediusConnections)
            .where(SceMediusConnections.service == sa.bindparam("service"))
            .cte("used")
        )
        candidate = sa.union_all(
            sa.select(sa.literal(-1).label("n")),
            sa.select(used_cte.c.n).select_from(used_cte),
        ).subquery("candidate")
        idx = db.scalar(
            sa.select(sa.func.min(candidate.c.n + sa.literal(1)))
            .select_from(candidate)
            .where(
                sa.not_(
                    (candidate.c.n + sa.literal(1)).in_(
                        sa.select(used_cte.c.n).select_from(used_cte)
                    )
                )
            ),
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
                sa.select(sa.func.count())
                .select_from(SceMediusConnections)
                .where(SceMediusConnections.service == sa.bindparam("service")),
                params,
            )
            or 1
        )
    return ch
