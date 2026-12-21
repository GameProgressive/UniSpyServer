import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

from backends.library.database.protocols.sony_computer_entertainment import (
    SceMasAccounts,
    SceMasSessions,
)


def insert_mas_accounts(db: Session, params):
    return db.scalar(
        pg.insert(SceMasAccounts)
        .values(
            {
                "username": sa.bindparam("name"),
                "account_grant": sa.bindparam("grant"),
                "grant_envelope": sa.bindparam("envelope"),
                "account_type": sa.bindparam("kind"),
                "created_at": sa.bindparam("created"),
            }
        )
        .on_conflict_do_nothing(index_elements=["username"])
        .returning(SceMasAccounts.accountid)
        .execution_options(dml_strategy="orm"),
        params,
    )


def update_mas_accounts(db: Session, params):
    return db.execute(
        sa.update(SceMasAccounts)
        .values({"last_login_at": params["now"]})
        .where(SceMasAccounts.accountid == params["id"])
        .execution_options(synchronize_session=False)
    )


def delete_mas_sessions(db: Session, params):
    return db.execute(
        sa.delete(SceMasSessions)
        .where(SceMasSessions.expires_at <= sa.bindparam("now"))
        .execution_options(synchronize_session=False),
        params,
    )


def insert_mas_sessions(db: Session, params):
    return db.execute(
        pg.insert(SceMasSessions)
        .values(
            {
                "token_hash": sa.bindparam("token"),
                "accountid": sa.bindparam("id"),
                "app_id": sa.bindparam("app"),
                "session_key": sa.bindparam("key"),
                "expires_at": sa.bindparam("expiry"),
            }
        )
        .execution_options(dml_strategy="orm"),
        params,
    )


def find_account(db: Session, username: str):
    lookup = (
        sa.select(
            SceMasAccounts.accountid,
            SceMasAccounts.account_grant,
            SceMasAccounts.grant_envelope,
            SceMasAccounts.account_type,
        )
        .select_from(SceMasAccounts)
        .where(SceMasAccounts.username == sa.bindparam("name"))
    )
    return db.execute(lookup, {"name": username}).one_or_none()
