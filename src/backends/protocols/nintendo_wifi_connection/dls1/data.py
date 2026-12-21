import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

from backends.library.database.protocols.nintendo_wifi_connection import (
    DwcDls1Content,
    DwcDls1Policies,
)


def insert_dls1_policies(db: Session, params):
    incoming = pg.insert(DwcDls1Policies).values(
        {
            "environment": sa.bindparam("env"),
            "gamecd": sa.bindparam("code"),
            "selection_mode": sa.bindparam("mode"),
            "force_single_count": sa.bindparam("single"),
            "account_grant": sa.bindparam("digest"),
            "grant_envelope": sa.bindparam("envelope"),
            "enabled": sa.bindparam("enabled"),
        }
    )
    return db.execute(
        incoming.on_conflict_do_update(
            index_elements=["environment", "gamecd"],
            set_={
                "selection_mode": incoming.excluded.selection_mode,
                "force_single_count": incoming.excluded.force_single_count,
                "account_grant": incoming.excluded.account_grant,
                "grant_envelope": incoming.excluded.grant_envelope,
                "enabled": incoming.excluded.enabled,
            },
        ).execution_options(dml_strategy="orm"),
        params,
    )


def insert_dls1_content(db: Session, params):
    incoming = pg.insert(DwcDls1Content).values(
        {
            "environment": sa.bindparam("env"),
            "gamecd": sa.bindparam("code"),
            "filename": sa.bindparam("name"),
            "description": sa.bindparam("description"),
            "attr1": sa.bindparam("a"),
            "attr2": sa.bindparam("b"),
            "attr3": sa.bindparam("c"),
            "starts_at": sa.bindparam("start"),
            "ends_at": sa.bindparam("end"),
            "body": sa.bindparam("body"),
            "asset_size": sa.bindparam("asset_size"),
        }
    )
    return db.execute(
        incoming.on_conflict_do_update(
            index_elements=["environment", "gamecd", "filename"],
            set_={
                "description": incoming.excluded.description,
                "attr1": incoming.excluded.attr1,
                "attr2": incoming.excluded.attr2,
                "attr3": incoming.excluded.attr3,
                "starts_at": incoming.excluded.starts_at,
                "ends_at": incoming.excluded.ends_at,
                "body": incoming.excluded.body,
                "asset_size": incoming.excluded.asset_size,
            },
        ).execution_options(dml_strategy="orm"),
        params,
    )


def delete_dls1_content(db: Session, params):
    return db.execute(
        sa.delete(DwcDls1Content)
        .where(
            sa.and_(
                (DwcDls1Content.environment == sa.bindparam("env")),
                (DwcDls1Content.gamecd == sa.bindparam("code")),
                (DwcDls1Content.filename == sa.bindparam("name")),
            )
        )
        .execution_options(synchronize_session=False),
        params,
    )


def select_dls1_policies(db: Session, params):
    return db.execute(
        sa.select(
            DwcDls1Policies.selection_mode,
            DwcDls1Policies.force_single_count,
            DwcDls1Policies.account_grant,
            DwcDls1Policies.grant_envelope,
            DwcDls1Policies.enabled,
        )
        .select_from(DwcDls1Policies)
        .where(
            sa.and_(
                (DwcDls1Policies.environment == sa.bindparam("env")),
                (DwcDls1Policies.gamecd == sa.bindparam("code")),
            )
        )
        .with_for_update(read=True),
        params,
    )


def select_download(db: Session, params):
    return db.scalar(
        sa.select(sa.func.count())
        .select_from(DwcDls1Content)
        .where(
            sa.and_(
                (DwcDls1Content.environment == sa.bindparam("env")),
                (DwcDls1Content.gamecd == sa.bindparam("code")),
                sa.or_(
                    DwcDls1Content.starts_at.is_(None),
                    (DwcDls1Content.starts_at <= sa.bindparam("now")),
                ),
                sa.or_(
                    DwcDls1Content.ends_at.is_(None),
                    (DwcDls1Content.ends_at >= sa.bindparam("now")),
                ),
                sa.or_(
                    (sa.bindparam("a") == sa.literal("")),
                    (DwcDls1Content.attr1 == sa.bindparam("a")),
                ),
                sa.or_(
                    (sa.bindparam("b") == sa.literal("")),
                    (DwcDls1Content.attr2 == sa.bindparam("b")),
                ),
                sa.or_(
                    (sa.bindparam("c") == sa.literal("")),
                    (DwcDls1Content.attr3 == sa.bindparam("c")),
                ),
            )
        ),
        params,
    )


def select_download_download(db: Session, params):
    return db.scalar(
        sa.select(DwcDls1Content.body)
        .select_from(DwcDls1Content)
        .where(
            sa.and_(
                (DwcDls1Content.environment == sa.bindparam("env")),
                (DwcDls1Content.gamecd == sa.bindparam("code")),
                sa.or_(
                    DwcDls1Content.starts_at.is_(None),
                    (DwcDls1Content.starts_at <= sa.bindparam("now")),
                ),
                sa.or_(
                    DwcDls1Content.ends_at.is_(None),
                    (DwcDls1Content.ends_at >= sa.bindparam("now")),
                ),
                sa.or_(
                    (sa.bindparam("a") == sa.literal("")),
                    (DwcDls1Content.attr1 == sa.bindparam("a")),
                ),
                sa.or_(
                    (sa.bindparam("b") == sa.literal("")),
                    (DwcDls1Content.attr2 == sa.bindparam("b")),
                ),
                sa.or_(
                    (sa.bindparam("c") == sa.literal("")),
                    (DwcDls1Content.attr3 == sa.bindparam("c")),
                ),
                (DwcDls1Content.filename == sa.bindparam("name")),
            )
        ),
        params,
    )


def _listing():
    return (
        sa.select(
            DwcDls1Content.filename,
            DwcDls1Content.description,
            DwcDls1Content.attr1,
            DwcDls1Content.attr2,
            DwcDls1Content.attr3,
            DwcDls1Content.asset_size,
        )
        .select_from(DwcDls1Content)
        .where(
            sa.and_(
                (DwcDls1Content.environment == sa.bindparam("env")),
                (DwcDls1Content.gamecd == sa.bindparam("code")),
                sa.or_(
                    DwcDls1Content.starts_at.is_(None),
                    (DwcDls1Content.starts_at <= sa.bindparam("now")),
                ),
                sa.or_(
                    DwcDls1Content.ends_at.is_(None),
                    (DwcDls1Content.ends_at >= sa.bindparam("now")),
                ),
                sa.or_(
                    (sa.bindparam("a") == sa.literal("")),
                    (DwcDls1Content.attr1 == sa.bindparam("a")),
                ),
                sa.or_(
                    (sa.bindparam("b") == sa.literal("")),
                    (DwcDls1Content.attr2 == sa.bindparam("b")),
                ),
                sa.or_(
                    (sa.bindparam("c") == sa.literal("")),
                    (DwcDls1Content.attr3 == sa.bindparam("c")),
                ),
            )
        )
    )


def single_listing(db: Session, params, day: int | None):
    query = _listing()
    if day is None:
        query = query.order_by(sa.func.random()).limit(1)
    else:
        # A zero-based ordinal can only wrap when there are fewer than day + 1 rows.
        query = query.order_by(DwcDls1Content.filename).limit(day + 1)
    return db.execute(query, params)


def query_listing(db: Session, params):
    query = (
        _listing()
        .order_by(DwcDls1Content.filename)
        .limit(params["size"])
        .offset(params["start"])
        .execution_options(yield_per=256)
    )
    return db.execute(query, params)
