import sqlalchemy as sa
from sqlalchemy import Engine, create_engine

from core.configs import CONFIG

_engine: Engine | None = None


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        _engine = create_engine(
            CONFIG.backend.postgresql.url.replace(
                "postgresql://", "postgresql+psycopg://", 1
            ),
            native_inet_types=False,
            pool_pre_ping=True,
            hide_parameters=True,
            pool_timeout=3,
            connect_args={"connect_timeout": 3},
        )
    return _engine


def init_database():
    engine = get_engine()
    with engine.connect() as conn:
        conn.execute(sa.select(sa.literal(1))).first()
