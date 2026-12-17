import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

from backends.library.database.protocols.nintendo_wifi_connection import DwcWappAssets


def insert_wapp_assets(db: Session, params):
    incoming = pg.insert(DwcWappAssets).values(
        {
            "path": sa.bindparam("path"),
            "content_type": sa.bindparam("mime"),
            "etag": sa.bindparam("etag"),
            "last_modified": sa.bindparam("modified"),
            "body": sa.bindparam("body"),
        }
    )
    return db.execute(
        incoming.on_conflict_do_update(
            index_elements=["path"],
            set_={
                "content_type": incoming.excluded.content_type,
                "etag": incoming.excluded.etag,
                "last_modified": incoming.excluded.last_modified,
                "body": incoming.excluded.body,
                "updated_at": sa.func.now(),
            },
        ).execution_options(dml_strategy="orm"),
        params,
    )


def select_wapp_assets(db: Session, params):
    return db.scalar(
        sa.select(DwcWappAssets.body)
        .select_from(DwcWappAssets)
        .where(DwcWappAssets.path == sa.bindparam("path")),
        params,
    )


def select_wapp_assets_handle(db: Session, params):
    return db.execute(
        sa.select(
            DwcWappAssets.content_type,
            DwcWappAssets.etag,
            DwcWappAssets.last_modified,
            sa.func.octet_length(DwcWappAssets.body).label("size"),
        )
        .select_from(DwcWappAssets)
        .where(DwcWappAssets.path == sa.bindparam("path"))
        .with_for_update(read=True),
        params,
    )
