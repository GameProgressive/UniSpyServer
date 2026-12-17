import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

from backends.library.database.protocols.sony_computer_entertainment import (
    SceDnasErrorResponse,
    SceDnasResponses,
    SceDnasSessions,
    SceDnasTitles,
)


def delete_dnas_sessions(db: Session):
    return db.execute(
        sa.delete(SceDnasSessions)
        .where(SceDnasSessions.expires_at <= sa.func.now())
        .execution_options(synchronize_session=False)
    )


def insert_dnas_sessions(db: Session, params):
    incoming = pg.insert(SceDnasSessions).values(
        {
            "token_hash": sa.bindparam("hash"),
            "region": sa.bindparam("region"),
            "client_ip": sa.bindparam("ip"),
            "title_id": sa.bindparam("title"),
            "challenge": sa.bindparam("echo"),
        }
    )
    return db.execute(
        incoming.on_conflict_do_update(
            index_elements=["token_hash", "region", "client_ip"],
            set_={
                "title_id": incoming.excluded.title_id,
                "challenge": incoming.excluded.challenge,
                "expires_at": incoming.excluded.expires_at,
            },
        ).execution_options(dml_strategy="orm"),
        params,
    )


def select_dnas_titles(db: Session, params):
    return db.execute(
        sa.select(
            SceDnasTitles.title_id, SceDnasTitles.token_prefix, SceDnasTitles.sealed_key
        )
        .select_from(SceDnasTitles)
        .where(
            sa.and_(
                (SceDnasTitles.title_id == sa.bindparam("id")), SceDnasTitles.enabled
            )
        )
        .with_for_update(read=True),
        params,
    )


def select_dnas_sessions(db: Session, match, params):
    return db.scalar(
        sa.select(SceDnasSessions.challenge)
        .select_from(
            sa.join(
                SceDnasSessions,
                SceDnasTitles,
                SceDnasSessions.title_id == SceDnasTitles.title_id,
            )
        )
        .where(
            sa.and_(
                (getattr(SceDnasSessions, match) == sa.bindparam("value")),
                (SceDnasSessions.region == sa.bindparam("region")),
                (SceDnasSessions.client_ip == sa.cast(sa.bindparam("ip"), pg.INET)),
                (SceDnasSessions.expires_at > sa.func.now()),
                SceDnasTitles.enabled,
            )
        )
        .limit(sa.literal(1)),
        params,
    )


def select_dnas_responses(db: Session, params):
    return db.scalar(
        sa.select(SceDnasResponses.body)
        .select_from(SceDnasResponses)
        .where(
            sa.and_(
                (SceDnasResponses.region == sa.bindparam("region")),
                (SceDnasResponses.endpoint == sa.bindparam("endpoint")),
                (SceDnasResponses.title_auth_id == sa.bindparam("title")),
                (SceDnasResponses.request_kind == sa.bindparam("kind")),
            )
        ),
        params,
    )


def select_dnas_error_response(db: Session):
    return db.scalar(
        sa.select(SceDnasErrorResponse.body).select_from(SceDnasErrorResponse)
    )


def insert_dnas_error_response(db: Session, params):
    incoming = pg.insert(SceDnasErrorResponse).values(
        {"singleton": sa.true(), "body": sa.bindparam("value")}
    )
    return db.execute(
        incoming.on_conflict_do_update(
            index_elements=["singleton"], set_={"body": incoming.excluded.body}
        ).execution_options(dml_strategy="orm"),
        params,
    )


def insert_dnas_responses(db: Session, params):
    incoming = pg.insert(SceDnasResponses).values(
        {
            "region": sa.bindparam("region"),
            "endpoint": sa.bindparam("endpoint"),
            "title_auth_id": sa.bindparam("title"),
            "request_kind": sa.bindparam("kind"),
            "body": sa.bindparam("body"),
        }
    )
    return db.execute(
        incoming.on_conflict_do_update(
            index_elements=["region", "endpoint", "title_auth_id", "request_kind"],
            set_={"body": incoming.excluded.body},
        ).execution_options(dml_strategy="orm"),
        params,
    )


def delete_dnas_sessions_register(db: Session, params):
    return db.execute(
        sa.delete(SceDnasSessions)
        .where(SceDnasSessions.title_id == sa.bindparam("id"))
        .execution_options(synchronize_session=False),
        params,
    )


def insert_dnas_titles(db: Session, params):
    incoming = pg.insert(SceDnasTitles).values(
        {
            "title_id": sa.bindparam("id"),
            "name": sa.bindparam("name"),
            "key_ref": sa.bindparam("ref"),
            "token_prefix": sa.bindparam("prefix"),
            "sealed_key": sa.bindparam("sealed"),
        }
    )
    return db.execute(
        incoming.on_conflict_do_update(
            index_elements=["title_id"],
            set_={
                "name": incoming.excluded.name,
                "key_ref": incoming.excluded.key_ref,
                "token_prefix": incoming.excluded.token_prefix,
                "sealed_key": incoming.excluded.sealed_key,
                "enabled": sa.true(),
                "created_at": sa.func.now(),
            },
        )
        .returning(
            SceDnasTitles.title_id,
            SceDnasTitles.name,
            SceDnasTitles.key_ref,
            SceDnasTitles.token_prefix,
            SceDnasTitles.enabled,
            sa.cast(
                sa.func.floor(sa.extract("epoch", SceDnasTitles.created_at)),
                sa.BigInteger,
            ).label("created_at"),
        )
        .execution_options(dml_strategy="orm"),
        params,
    )


def delete_dnas_titles(db: Session, params):
    return db.scalar(
        sa.delete(SceDnasTitles)
        .where(SceDnasTitles.title_id == sa.bindparam("title"))
        .returning(SceDnasTitles.title_id)
        .execution_options(synchronize_session=False),
        params,
    )


def select_dnas_titles_handle(db: Session):
    return db.execute(
        sa.select(
            SceDnasTitles.title_id,
            SceDnasTitles.name,
            SceDnasTitles.key_ref,
            SceDnasTitles.token_prefix,
            SceDnasTitles.enabled,
            sa.cast(
                sa.func.floor(sa.extract("epoch", SceDnasTitles.created_at)),
                sa.BigInteger,
            ).label("created_at"),
        )
        .select_from(SceDnasTitles)
        .order_by(SceDnasTitles.title_id)
    )
