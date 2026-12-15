"""PostgreSQL stores last-seen metadata. Redis leases determine liveness."""
from datetime import timezone
from uuid import UUID

from redis import Redis
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from backends.library.database.pg_orm import FrontendInfo, get_engine
from frontends.gamespy.library.configs import CONFIG, ServerConfig

LEASE_SECONDS = 90
leases = Redis.from_url(CONFIG.redis.url, socket_connect_timeout=2, socket_timeout=2,
                        decode_responses=True)


def init_registry():
    # Old SQL dumps omit frontend_info. Serialize initial creation across workers.
    with get_engine().begin() as conn:
        conn.execute(text("SELECT pg_advisory_xact_lock(78254012)"))
        FrontendInfo.__table__.create(conn, checkfirst=True)


def lease_key(server_id: UUID, name: str) -> str:
    return f"unispy:frontend:{server_id}:{name}"


def register_services(config: ServerConfig, external_ip: str, instance: UUID) -> dict:
    key = lease_key(config.server_id, config.server_name)
    with Session(get_engine()) as session, session.begin():
        # Existing installations have no composite unique constraint.
        session.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
                        {"key": key})
        info = session.scalar(select(FrontendInfo).where(
            FrontendInfo.server_id == config.server_id,
            FrontendInfo.server_name == config.server_name,
        ))
        if info is None:
            info = FrontendInfo(server_id=config.server_id, server_name=config.server_name)
            session.add(info)
        info.external_ip = external_ip
        info.listening_ip = config.listening_address
        info.listening_port = config.listening_port
        info.update_time = func.timezone("UTC", func.now())
    leases.set(key, str(instance), ex=LEASE_SECONDS)
    return {"status": "online", "ttl": LEASE_SECONDS}


def unregister(server_id: UUID, name: str, instance: UUID):
    # A delayed shutdown must not delete a replacement process's lease.
    return bool(leases.eval(
        "if redis.call('get', KEYS[1]) == ARGV[1] then "
        "return redis.call('del', KEYS[1]) else return 0 end",
        1, lease_key(server_id, name), str(instance)
    ))


def list_services():
    with Session(get_engine()) as session:
        records = session.scalars(select(FrontendInfo).order_by(FrontendInfo.id)).all()
        if not records:
            return []
        owners = leases.mget([lease_key(r.server_id, r.server_name) for r in records])
        return [dict(server_id=r.server_id, server_name=r.server_name,
                     updated_at=r.update_time.replace(tzinfo=timezone.utc), online=owner is not None)
                for r, owner in zip(records, owners)]
