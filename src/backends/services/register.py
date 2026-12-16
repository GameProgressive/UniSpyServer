"""PostgreSQL records lease ownership. A matching Redis lease proves liveness."""

from datetime import UTC
from uuid import UUID

from redis import Redis
from sqlalchemy import func, select, text, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from backends.library.database.common import FrontendInfo
from backends.library.database.engine import get_engine
from core.configs import CONFIG, ServerConfig

LEASE_SECONDS = 90
# NULL is reserved for rows migrated from a deployment without ownership.
REVOKED = UUID(int=0)
leases = Redis.from_url(
    CONFIG.backend.redis.url,
    socket_connect_timeout=2,
    socket_timeout=2,
    decode_responses=True,
)


class LeaseConflict(Exception):
    """A heartbeat cannot register a new frontend or replace another one."""


def init_registry() -> None:
    with get_engine().connect() as conn:
        conn.execute(
            text("SELECT protocol, instance_id FROM common.frontend_info LIMIT 0")
        )


def lease_key(server_id: UUID, name: str, protocol: str = "gamespy") -> str:
    return f"unispy:frontend:{protocol}:{server_id}:{name}"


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
    key = lease_key(config.server_id, config.server_name, config.protocol)
    metadata = {
        "instance_id": instance,
        "external_ip": external_ip,
        "listening_ip": config.listening_address,
        "listening_port": config.listening_port,
        "update_time": func.timezone("UTC", func.clock_timestamp()),
    }
    # All mutations of this identity hold the same PostgreSQL row lock through
    # their Redis write. A failed Redis operation rolls back the metadata update.
    with Session(get_engine()) as db, db.begin():
        if renew:
            row = _locked_registration(
                db, config.server_id, config.server_name, config.protocol
            )
            if row is None or row.instance_id not in (None, instance):
                raise LeaseConflict(
                    "Frontend registration is no longer owned by this instance"
                )
            if row.instance_id is None and leases.get(key) not in (None, str(instance)):
                raise LeaseConflict("Another frontend owns the pre-upgrade lease")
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
        leases.set(key, str(instance), ex=LEASE_SECONDS)
    return {"status": "online", "ttl": LEASE_SECONDS}


def register_services(config: ServerConfig, external_ip: str, instance: UUID) -> dict:
    return _activate(config, external_ip, instance, renew=False)


def heartbeat_services(config: ServerConfig, external_ip: str, instance: UUID) -> dict:
    return _activate(config, external_ip, instance, renew=True)


def unregister(
    server_id: UUID, name: str, instance: UUID, protocol: str = "gamespy"
) -> bool:
    key = lease_key(server_id, name, protocol)
    with Session(get_engine()) as db, db.begin():
        row = _locked_registration(db, server_id, name, protocol)
        if (
            row is None
            or instance == REVOKED
            or row.instance_id not in (None, instance)
        ):
            return False
        if row.instance_id is None and leases.get(key) != str(instance):
            return False
        # Even after expiry, revoke the owner's right to renew. Returning False
        # then means there was no live Redis lease left to remove.
        row.instance_id = REVOKED
        db.flush()
        return bool(
            leases.eval(
                "if redis.call('get', KEYS[1]) == ARGV[1] then "
                "return redis.call('del', KEYS[1]) else return 0 end",
                1,
                key,
                str(instance),
            )
        )


def list_services(
    protocol: str | None = None,
    name: str | None = None,
    online: bool | None = None,
    server_id: UUID | None = None,
) -> list[dict]:
    query = select(FrontendInfo).order_by(FrontendInfo.id)
    if protocol is not None:
        query = query.where(FrontendInfo.protocol == protocol)
    if name is not None:
        query = query.where(FrontendInfo.server_name == name)
    if server_id is not None:
        query = query.where(FrontendInfo.server_id == server_id)
    with Session(get_engine()) as db:
        records = db.scalars(query).all()
        if not records:
            return []
        owners = leases.mget(
            [lease_key(r.server_id, r.server_name, r.protocol) for r in records]
        )
        result = []
        for row, owner in zip(records, owners, strict=True):
            live = (
                owner is not None
                and row.instance_id != REVOKED
                and (row.instance_id is None or owner == str(row.instance_id))
            )
            if online is None or live == online:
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
