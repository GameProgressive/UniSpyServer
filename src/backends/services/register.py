"""PostgreSQL owns registrations and evaluates heartbeat freshness."""

from datetime import UTC, timedelta
from uuid import UUID

from sqlalchemy import func, select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from backends.library.database.common import FrontendInfo
from backends.library.database.engine import get_engine
from core.configs import ServerConfig

LEASE_SECONDS = 90
# NULL is reserved for rows migrated from a deployment without ownership.
REVOKED = UUID(int=0)


def _online():
    return (
        FrontendInfo.instance_id.is_not(None)
        & (FrontendInfo.instance_id != REVOKED)
        & (
            FrontendInfo.update_time
            > func.timezone("UTC", func.statement_timestamp())
            - timedelta(seconds=LEASE_SECONDS)
        )
    )


class LeaseConflict(Exception):
    """A heartbeat cannot register a new frontend or replace another one."""


def init_registry() -> None:
    with get_engine().connect() as conn:
        conn.execute(
            text("SELECT protocol, instance_id FROM common.frontend_info LIMIT 0")
        )


def _locked_registration(
    db: Session, server_id: UUID, name: str, protocol: str
) -> FrontendInfo | None:
    return db.scalar(
        select(FrontendInfo)
        .filter_by(protocol=protocol, server_id=server_id, server_name=name)
        .with_for_update()
    )


def _activate(
    config: ServerConfig, external_ip: str, instance: UUID, *, renew: bool
) -> dict:
    if instance == REVOKED:
        raise LeaseConflict("A nonzero instance UUID is required")
    metadata = {
        "instance_id": instance,
        "external_ip": external_ip,
        "listening_ip": config.listening_address,
        "listening_port": config.listening_port,
        "update_time": func.timezone("UTC", func.clock_timestamp()),
    }
    with Session(get_engine()) as db, db.begin():
        if renew:
            row = _locked_registration(
                db, config.server_id, config.server_name, config.protocol
            )
            if row is None or row.instance_id not in (None, instance):
                raise LeaseConflict(
                    "Frontend registration is no longer owned by this instance"
                )
            # Avoid consuming a sequence number for each periodic heartbeat.
            db.execute(
                update(FrontendInfo).where(FrontendInfo.id == row.id).values(**metadata)
            )
        else:
            stmt = insert(FrontendInfo).values(
                protocol=config.protocol,
                server_id=config.server_id,
                server_name=config.server_name,
                **metadata,
            )
            db.execute(
                stmt.on_conflict_do_update(
                    constraint="frontend_identity", set_=metadata
                )
            )
    return {"status": "online", "ttl": LEASE_SECONDS}


def register_services(config: ServerConfig, external_ip: str, instance: UUID) -> dict:
    return _activate(config, external_ip, instance, renew=False)


def heartbeat_services(config: ServerConfig, external_ip: str, instance: UUID) -> dict:
    return _activate(config, external_ip, instance, renew=True)


def unregister(
    server_id: UUID, name: str, instance: UUID, protocol: str = "gamespy"
) -> bool:
    with Session(get_engine()) as db, db.begin():
        row = _locked_registration(db, server_id, name, protocol)
        if row is None or instance == REVOKED or row.instance_id != instance:
            return False
        live = db.scalar(select(_online()).where(FrontendInfo.id == row.id))
        row.instance_id = REVOKED
        return bool(live)


def list_services(
    protocol: str | None = None,
    name: str | None = None,
    online: bool | None = None,
    server_id: UUID | None = None,
) -> list[dict]:
    query = select(FrontendInfo, _online()).order_by(FrontendInfo.id)
    if protocol is not None:
        query = query.where(FrontendInfo.protocol == protocol)
    if name is not None:
        query = query.where(FrontendInfo.server_name == name)
    if server_id is not None:
        query = query.where(FrontendInfo.server_id == server_id)
    if online is not None:
        query = query.where(_online() == online)
    with Session(get_engine()) as db:
        result = []
        for row, live in db.execute(query):
            result.append(
                {
                    "protocol": row.protocol,
                    "server_id": row.server_id,
                    "server_name": row.server_name,
                    "external_ip": row.external_ip,
                    "listening_ip": row.listening_ip,
                    "listening_port": row.listening_port,
                    "updated_at": row.update_time.replace(tzinfo=UTC),
                    "online": live,
                }
            )
        return result
