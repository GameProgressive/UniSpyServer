import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

from backends.library.database.protocols.team17 import (
    Team17ContentResources,
    Team17Titles,
)


def insert_titles(db: Session, replace, params):
    incoming = pg.insert(Team17Titles).values(
        {
            "title_key": sa.bindparam("title_key"),
            "display_name": sa.bindparam("display_name"),
            "enabled": sa.bindparam("enabled"),
        }
    )
    return db.execute(
        (
            incoming.on_conflict_do_update(
                index_elements=["title_key"],
                set_={
                    "display_name": incoming.excluded.display_name,
                    "enabled": incoming.excluded.enabled,
                    "updated_at": sa.func.now(),
                },
            ).execution_options(dml_strategy="orm")
            if replace
            else incoming.on_conflict_do_nothing().execution_options(dml_strategy="orm")
        ),
        params,
    )


def insert_content_resources(db: Session, replace, params):
    incoming = pg.insert(Team17ContentResources).values(
        {
            "title_key": sa.bindparam("title_key"),
            "host": sa.bindparam("host"),
            "path": sa.bindparam("path"),
            "content_type": sa.bindparam("content_type"),
            "body": sa.bindparam("body"),
            "cache_control": sa.bindparam("cache_control"),
            "enabled": sa.bindparam("enabled"),
        }
    )
    return db.execute(
        (
            incoming.on_conflict_do_update(
                index_elements=["host", "path"],
                set_={
                    "title_key": incoming.excluded.title_key,
                    "content_type": incoming.excluded.content_type,
                    "body": incoming.excluded.body,
                    "cache_control": incoming.excluded.cache_control,
                    "enabled": incoming.excluded.enabled,
                    "updated_at": sa.func.now(),
                },
            ).execution_options(dml_strategy="orm")
            if replace
            else incoming.on_conflict_do_nothing().execution_options(dml_strategy="orm")
        ),
        params,
    )


def select_content_resources(db: Session, params):
    return db.execute(
        sa.select(
            sa.case(
                (sa.bindparam("head"), sa.null()), else_=Team17ContentResources.body
            ).label("body"),
            sa.func.octet_length(Team17ContentResources.body).label("length"),
            Team17ContentResources.content_type,
            Team17ContentResources.cache_control,
        )
        .select_from(
            sa.join(
                Team17ContentResources,
                Team17Titles,
                Team17ContentResources.title_key == Team17Titles.title_key,
            )
        )
        .where(
            sa.and_(
                (Team17ContentResources.host == sa.bindparam("host")),
                (Team17ContentResources.path == sa.bindparam("path")),
                Team17ContentResources.enabled,
                Team17Titles.enabled,
            )
        ),
        params,
    )
