import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

from backends.library.database.protocols.sony_computer_entertainment import (
    SceSvoAccounts,
    SceSvoSessions,
)


def delete_svo_sessions(db: Session):
    return db.execute(
        sa.delete(SceSvoSessions)
        .where(SceSvoSessions.expires_at <= sa.func.now())
        .execution_options(synchronize_session=False)
    )


def insert_svo_accounts(db: Session, params):
    incoming = pg.insert(SceSvoAccounts).values(
        {"app_id": sa.bindparam("app_id"), "name": sa.bindparam("name")}
    )
    return db.execute(
        incoming.on_conflict_do_update(
            index_elements=["app_id", "name"], set_={"name": incoming.excluded.name}
        )
        .returning(SceSvoAccounts.account_id)
        .execution_options(dml_strategy="orm"),
        params,
    )


def insert_svo_sessions(db: Session, params):
    return db.execute(
        pg.insert(SceSvoSessions)
        .values(
            {"key_hash": sa.bindparam("digest"), "account_id": sa.bindparam("account")}
        )
        .returning(
            sa.cast(
                sa.func.floor(sa.extract("epoch", SceSvoSessions.created_at)),
                sa.BigInteger,
            )
        )
        .execution_options(dml_strategy="orm"),
        params,
    )


def delete_svo_sessions_handle(db: Session, params):
    return db.execute(
        sa.delete(SceSvoSessions)
        .where(SceSvoSessions.key_hash == sa.bindparam("hash"))
        .execution_options(synchronize_session=False),
        params,
    )
