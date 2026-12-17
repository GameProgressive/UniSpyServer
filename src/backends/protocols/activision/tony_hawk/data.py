import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

from backends.library.database.protocols.activision import (
    ActivisionThAssets,
    ActivisionThPublicationSettings,
    ActivisionThReviewers,
    ActivisionThUploadRate,
    ActivisionThUploads,
    ActivisionThVaults,
)


def delete_th_upload_rate(db: Session):
    return db.execute(
        sa.delete(ActivisionThUploadRate)
        .where(
            ActivisionThUploadRate.started_at
            <= (
                sa.func.clock_timestamp()
                - sa.cast(sa.literal("60 seconds"), pg.INTERVAL)
            )
        )
        .execution_options(synchronize_session=False)
    )


def insert_th_uploads(db: Session, params):
    return db.execute(
        pg.insert(ActivisionThUploads)
        .values(
            {
                "root": sa.bindparam("root"),
                "filename": sa.bindparam("name"),
                "upload": sa.cast(
                    sa.type_coerce(sa.bindparam("metadata"), sa.Text), pg.JSONB
                ),
                "body": sa.bindparam("body"),
            }
        )
        .execution_options(dml_strategy="orm"),
        params,
    )


def insert_th_upload_rate(db: Session, params):
    incoming = pg.insert(ActivisionThUploadRate).values(
        {"client_ip": sa.bindparam("ip")}
    )
    return db.scalar(
        incoming.on_conflict_do_update(
            index_elements=["client_ip"],
            set_={"attempts": (ActivisionThUploadRate.attempts + sa.literal(1))},
            where=(ActivisionThUploadRate.attempts < sa.bindparam("limit")),
        )
        .returning(ActivisionThUploadRate.attempts)
        .execution_options(dml_strategy="orm"),
        params,
    )


def select_th_publication_settings(db: Session):
    return db.execute(
        sa.select(
            ActivisionThPublicationSettings.upload_quota_files,
            ActivisionThPublicationSettings.upload_quota_bytes,
            ActivisionThPublicationSettings.uploads_per_minute,
        )
        .select_from(ActivisionThPublicationSettings)
        .where(ActivisionThPublicationSettings.singleton)
        .with_for_update()
    )


def select_th_uploads(db: Session):
    return db.execute(
        sa.select(
            sa.func.count(),
            sa.func.coalesce(
                sa.func.sum(sa.func.octet_length(ActivisionThUploads.body)),
                sa.literal(0),
            ),
        ).select_from(ActivisionThUploads)
    )


def select_th_vaults(db: Session):
    return db.execute(
        sa.select(ActivisionThVaults.filetype, ActivisionThVaults.root).select_from(
            ActivisionThVaults
        )
    )


def select_th_uploads_listing(db: Session, params):
    return db.execute(
        sa.select(
            ActivisionThUploads.filename,
            ActivisionThUploads.upload,
            sa.func.octet_length(ActivisionThUploads.body).label("size"),
        )
        .select_from(ActivisionThUploads)
        .where(
            sa.and_(
                (ActivisionThUploads.root == sa.bindparam("root")),
                (ActivisionThUploads.published == sa.bindparam("published")),
                (
                    ActivisionThUploads.upload.op("->>", return_type=sa.Text)(
                        sa.literal("filetype")
                    )
                    == sa.bindparam("type")
                ),
            )
        )
        .order_by(ActivisionThUploads.created_at.desc(), ActivisionThUploads.filename)
        .limit(sa.literal(1024)),
        params,
    )


def select_th_uploads_vault(db: Session, params):
    return db.scalar(
        sa.select(ActivisionThUploads.body)
        .select_from(ActivisionThUploads)
        .where(
            sa.and_(
                (ActivisionThUploads.root == sa.bindparam("root")),
                (ActivisionThUploads.filename == sa.bindparam("name")),
                (
                    ActivisionThUploads.upload.op("->>", return_type=sa.Text)(
                        sa.literal("filetype")
                    )
                    == sa.bindparam("type")
                ),
                sa.or_(ActivisionThUploads.published, sa.bindparam("review")),
            )
        ),
        params,
    )


def select_th_reviewers(db: Session, params):
    return db.execute(
        sa.select(
            ActivisionThVaults.filetype,
            sa.select(sa.literal(1))
            .select_from(ActivisionThReviewers)
            .where(ActivisionThReviewers.client_ip == sa.bindparam("ip"))
            .exists()
            .label("reviewer"),
        )
        .select_from(ActivisionThVaults)
        .where(ActivisionThVaults.root == sa.bindparam("root")),
        params,
    )


def select_th_assets(db: Session, params):
    return db.execute(
        sa.select(ActivisionThAssets.body, ActivisionThAssets.thug2_plain)
        .select_from(ActivisionThAssets)
        .where(
            sa.and_(
                (ActivisionThAssets.host == sa.bindparam("host")),
                (ActivisionThAssets.path == sa.bindparam("path")),
            )
        ),
        params,
    ).one_or_none()


def update_th_publication_settings(db: Session, params):
    return db.execute(
        sa.update(ActivisionThPublicationSettings)
        .values(
            {
                "upload_quota_bytes": params["upload_quota_bytes"],
                "upload_quota_files": params["upload_quota_files"],
                "uploads_per_minute": params["uploads_per_minute"],
            }
        )
        .where(ActivisionThPublicationSettings.singleton)
        .execution_options(synchronize_session=False)
    )


def delete_th_vaults(db: Session):
    return db.execute(
        sa.delete(ActivisionThVaults).execution_options(synchronize_session=False)
    )


def delete_th_assets(db: Session):
    return db.execute(
        sa.delete(ActivisionThAssets).execution_options(synchronize_session=False)
    )


def insert_th_vaults(db: Session, params):
    return db.execute(
        pg.insert(ActivisionThVaults)
        .values({"root": sa.bindparam("root"), "filetype": sa.bindparam("filetype")})
        .execution_options(dml_strategy="orm"),
        params,
    )


def insert_th_assets(db: Session, params):
    return db.execute(
        pg.insert(ActivisionThAssets)
        .values(
            {
                "host": sa.bindparam("host"),
                "path": sa.bindparam("path"),
                "body": sa.bindparam("body"),
                "thug2_plain": sa.bindparam("plain"),
            }
        )
        .execution_options(dml_strategy="orm"),
        params,
    )
