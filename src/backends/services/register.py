"""PostgreSQL stores last-seen metadata. Redis leases determine liveness."""

from datetime import UTC
from uuid import UUID

from redis import Redis
from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from backends.library.database.common import FrontendInfo
from backends.library.database.engine import get_engine
from core.configs import CONFIG, ServerConfig

LEASE_SECONDS = 90
leases = Redis.from_url(
    CONFIG.redis.url, socket_connect_timeout=2, socket_timeout=2, decode_responses=True
)


def init_registry():
    # Fail at startup if the schema migration has not run.
    with get_engine().connect() as conn:
        conn.execute(text("SELECT protocol FROM common.frontend_info LIMIT 0"))


def lease_key(server_id: UUID, name: str, protocol: str = "gamespy") -> str:
    return f"unispy:frontend:{protocol}:{server_id}:{name}"


def register_services(config: ServerConfig, external_ip: str, instance: UUID) -> dict:
    key = lease_key(config.server_id, config.server_name, config.protocol)
    metadata = {
        "external_ip": external_ip,
        "listening_ip": config.listening_address,
        "listening_port": config.listening_port,
        "update_time": func.timezone("UTC", func.now()),
    }
    stmt = insert(FrontendInfo).values(
        protocol=config.protocol,
        server_id=config.server_id,
        server_name=config.server_name,
        **metadata,
    )
    with get_engine().begin() as conn:
        conn.execute(
            stmt.on_conflict_do_update(constraint="frontend_identity", set_=metadata)
        )
    leases.set(key, str(instance), ex=LEASE_SECONDS)
    return {"status": "online", "ttl": LEASE_SECONDS}


def unregister(server_id: UUID, name: str, instance: UUID, protocol: str = "gamespy"):
    # A delayed shutdown must not delete a replacement process's lease.
    return bool(
        leases.eval(
            "if redis.call('get', KEYS[1]) == ARGV[1] then "
            "return redis.call('del', KEYS[1]) else return 0 end",
            1,
            lease_key(server_id, name, protocol),
            str(instance),
        )
    )


def list_services():
    with Session(get_engine()) as session:
        records = session.scalars(select(FrontendInfo).order_by(FrontendInfo.id)).all()
        if not records:
            return []
        owners = leases.mget(
            [lease_key(r.server_id, r.server_name, r.protocol) for r in records]
        )
        return [
            {
                "protocol": r.protocol,
                "server_id": r.server_id,
                "server_name": r.server_name,
                "updated_at": r.update_time.replace(tzinfo=UTC),
                "online": owner is not None,
            }
            for r, owner in zip(records, owners)
        ]
