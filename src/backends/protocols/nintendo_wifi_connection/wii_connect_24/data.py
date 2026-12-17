import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

from backends.library.database.protocols.nintendo_wifi_connection import (
    DwcWc24Accounts,
    DwcWc24DownloadContent,
    DwcWc24DownloadTasks,
)


def select_wc24_download_content(db: Session, params):
    return db.execute(
        sa.select(
            DwcWc24DownloadContent.body,
            DwcWc24DownloadContent.content_type,
            DwcWc24DownloadContent.etag,
            DwcWc24DownloadContent.updated_at,
        )
        .select_from(DwcWc24DownloadContent)
        .where(DwcWc24DownloadContent.content_key == sa.bindparam("key")),
        params,
    )


def select_wc24_accounts(db: Session, params):
    return db.scalars(
        sa.select(DwcWc24Accounts.mlid)
        .select_from(DwcWc24Accounts)
        .where(
            sa.and_(
                sa.not_(DwcWc24Accounts.disabled),
                (DwcWc24Accounts.mlid > sa.bindparam("cursor")),
            )
        )
        .order_by(DwcWc24Accounts.mlid)
        .limit(sa.bindparam("limit")),
        params,
    )


def select_wc24_download_tasks(db: Session, params):
    return db.scalars(
        sa.select(DwcWc24DownloadTasks.settings)
        .select_from(DwcWc24DownloadTasks)
        .where(
            sa.and_(
                sa.or_(
                    sa.bindparam("disabled"),
                    sa.cast(
                        DwcWc24DownloadTasks.settings.op("->>", return_type=sa.Text)(
                            sa.literal("enabled")
                        ),
                        sa.Boolean,
                    ),
                ),
                sa.or_(
                    (sa.bindparam("owner") == sa.literal("")),
                    (DwcWc24DownloadTasks.owner_mlid == sa.bindparam("owner")),
                ),
                sa.or_(
                    (sa.bindparam("app") == sa.literal("")),
                    (
                        DwcWc24DownloadTasks.settings.op("->>", return_type=sa.Text)(
                            sa.literal("app_id")
                        )
                        == sa.bindparam("app")
                    ),
                ),
            )
        )
        .order_by(
            sa.cast(
                DwcWc24DownloadTasks.settings.op("->>", return_type=sa.Text)(
                    sa.literal("priority")
                ),
                sa.Integer,
            ),
            DwcWc24DownloadTasks.task_id,
        ),
        params,
    )


def insert_wc24_download_content(db: Session, params):
    incoming = pg.insert(DwcWc24DownloadContent).values(
        {
            "content_key": sa.bindparam("key"),
            "body": sa.bindparam("body"),
            "etag": sa.bindparam("etag"),
            "content_type": sa.bindparam("ctype"),
        }
    )
    return db.execute(
        incoming.on_conflict_do_update(
            index_elements=["content_key"],
            set_={
                "body": incoming.excluded.body,
                "etag": incoming.excluded.etag,
                "content_type": incoming.excluded.content_type,
                "updated_at": sa.func.now(),
            },
            where=sa.or_(
                (DwcWc24DownloadContent.etag != incoming.excluded.etag),
                (DwcWc24DownloadContent.content_type != incoming.excluded.content_type),
            ),
        ).execution_options(dml_strategy="orm"),
        params,
    )


def delete_wc24_download_content(db: Session, params):
    return db.execute(
        sa.delete(DwcWc24DownloadContent)
        .where(DwcWc24DownloadContent.content_key == sa.bindparam("key"))
        .execution_options(synchronize_session=False),
        params,
    )


def insert_wc24_download_tasks(db: Session, params):
    incoming = pg.insert(DwcWc24DownloadTasks).values(
        {
            "task_id": sa.bindparam("id"),
            "owner_mlid": sa.bindparam("owner"),
            "content_key": sa.bindparam("key"),
            "settings": sa.cast(
                sa.type_coerce(sa.bindparam("settings"), sa.Text), pg.JSONB
            ),
        }
    )
    return db.execute(
        incoming.on_conflict_do_update(
            index_elements=["task_id"],
            set_={
                "owner_mlid": incoming.excluded.owner_mlid,
                "content_key": incoming.excluded.content_key,
                "settings": incoming.excluded.settings,
            },
        ).execution_options(dml_strategy="orm"),
        params,
    )


def delete_wc24_download_tasks(db: Session, params):
    return db.execute(
        sa.delete(DwcWc24DownloadTasks)
        .where(DwcWc24DownloadTasks.task_id == sa.bindparam("id"))
        .execution_options(synchronize_session=False),
        params,
    )


def select_wc24_download_content_operator(db: Session, params):
    return db.scalar(
        sa.select(DwcWc24DownloadContent.content_key)
        .select_from(DwcWc24DownloadContent)
        .where(DwcWc24DownloadContent.content_key == sa.bindparam("key"))
        .with_for_update(read=True, key_share=True),
        params,
    )


def select_wc24_accounts_operator(db: Session, params):
    return db.scalar(
        sa.select(DwcWc24Accounts.mlid)
        .select_from(DwcWc24Accounts)
        .where(DwcWc24Accounts.mlid == sa.bindparam("id"))
        .with_for_update(read=True, key_share=True),
        params,
    )


def select_wc24_accounts_2(db: Session, params):
    return db.scalar(
        sa.select(DwcWc24Accounts.mlid)
        .select_from(DwcWc24Accounts)
        .where(
            sa.and_(
                (DwcWc24Accounts.mlid == sa.bindparam("id")),
                sa.not_(DwcWc24Accounts.disabled),
            )
        ),
        params,
    )
