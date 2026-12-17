import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session, aliased

from backends.library.database.gamespy import Users
from backends.library.database.protocols.gamespy import (
    GamespyPtCurrentVersions,
    GamespyPtDistributions,
    GamespyPtFileMirrors,
    GamespyPtFiles,
    GamespyPtPatchRoutes,
    GamespyPtProducts,
    GamespyPtSubscriptions,
    GamespyPtUsageEvents,
    GamespyPtUsageHourly,
    GamespyPtUsageState,
    GamespyPtVersions,
)


def select_pt_subscriptions(db: Session, params):
    return db.scalar(
        sa.select(sa.literal(1))
        .select_from(
            sa.join(
                GamespyPtSubscriptions,
                Users,
                (Users.id == GamespyPtSubscriptions.user_id),
            )
        )
        .where(
            sa.and_(
                (Users.id == sa.bindparam("uid")),
                (sa.func.lower(Users.email) == sa.func.lower(sa.bindparam("email"))),
                sa.not_(Users.deleted),
                sa.not_(Users.banned),
                (GamespyPtSubscriptions.tier > sa.literal(0)),
                sa.or_(
                    GamespyPtSubscriptions.expires_at.is_(None),
                    (GamespyPtSubscriptions.expires_at > sa.func.now()),
                ),
            )
        ),
        params,
    )


def with_pt_files(db: Session, params):
    selected_cte = (
        sa.select(
            GamespyPtFiles.file_id,
            GamespyPtFiles.gamename,
            GamespyPtFiles.description,
            GamespyPtFiles.size,
        )
        .select_from(GamespyPtFiles)
        .where(
            sa.and_(
                (GamespyPtFiles.file_id == sa.bindparam("id")),
                GamespyPtFiles.gamename.in_([sa.literal(""), sa.bindparam("game")]),
            )
        )
        .order_by((GamespyPtFiles.gamename == sa.bindparam("game")).desc())
        .limit(sa.literal(1))
        .cte("selected")
    )
    return db.execute(
        sa.select(
            selected_cte.c.description,
            selected_cte.c.size,
            GamespyPtFileMirrors.name,
            GamespyPtFileMirrors.url,
        )
        .select_from(
            sa.join(
                selected_cte,
                GamespyPtFileMirrors,
                sa.and_(
                    selected_cte.c.file_id == GamespyPtFileMirrors.file_id,
                    selected_cte.c.gamename == GamespyPtFileMirrors.gamename,
                ),
                isouter=True,
            )
        )
        .order_by(GamespyPtFileMirrors.display_order)
        .limit(sa.bindparam("limit")),
        params,
    )


def insert_pt_products(db: Session, params):
    incoming = pg.insert(GamespyPtProducts).values(
        {
            "product_id": sa.bindparam("product"),
            "gamename": sa.func.coalesce(sa.bindparam("game"), sa.literal("")),
            "first_seen": sa.bindparam("ts"),
            "last_seen": sa.bindparam("ts"),
        }
    )
    return db.execute(
        incoming.on_conflict_do_update(
            index_elements=["product_id"],
            set_={
                "last_seen": sa.func.greatest(
                    GamespyPtProducts.last_seen, incoming.excluded.last_seen
                ),
                "gamename": sa.func.coalesce(
                    sa.func.nullif(GamespyPtProducts.gamename, sa.literal("")),
                    incoming.excluded.gamename,
                ),
            },
        ).execution_options(dml_strategy="orm"),
        params,
    )


def insert_pt_distributions(db: Session, params):
    incoming = pg.insert(GamespyPtDistributions).values(
        {
            "product_id": sa.bindparam("product"),
            "distribution_id": sa.bindparam("dist"),
            "first_seen": sa.bindparam("ts"),
            "last_seen": sa.bindparam("ts"),
        }
    )
    return db.execute(
        incoming.on_conflict_do_update(
            index_elements=["product_id", "distribution_id"],
            set_={
                "last_seen": sa.func.greatest(
                    GamespyPtDistributions.last_seen, incoming.excluded.last_seen
                )
            },
        ).execution_options(dml_strategy="orm"),
        params,
    )


def insert_pt_versions(db: Session, params):
    incoming = pg.insert(GamespyPtVersions).values(
        {
            "product_id": sa.bindparam("product"),
            "version_unique_id": sa.bindparam("version"),
            "display_name": sa.bindparam("version"),
            "first_seen": sa.bindparam("ts"),
            "last_seen": sa.bindparam("ts"),
        }
    )
    return db.execute(
        incoming.on_conflict_do_update(
            index_elements=["product_id", "version_unique_id"],
            set_={
                "last_seen": sa.func.greatest(
                    GamespyPtVersions.last_seen, incoming.excluded.last_seen
                )
            },
        ).execution_options(dml_strategy="orm"),
        params,
    )


def insert_pt_usage_events(db: Session, params):
    return db.execute(
        pg.insert(GamespyPtUsageEvents)
        .values(
            {
                "user_id": sa.bindparam("uid"),
                "product_id": sa.bindparam("product"),
                "version_unique_id": sa.bindparam("version"),
                "distribution_id": sa.bindparam("dist"),
                "unique_id": sa.bindparam("unique"),
                "gamename": sa.bindparam("game"),
                "created_at": sa.bindparam("ts"),
                "event_kind": sa.bindparam("kind"),
            }
        )
        .execution_options(dml_strategy="orm"),
        params,
    )


def insert_pt_usage_hourly(db: Session, params):
    incoming = pg.insert(GamespyPtUsageHourly).values(
        {
            "bucket_start": sa.bindparam("bucket"),
            "product_id": sa.bindparam("product"),
            "version_unique_id": sa.bindparam("version"),
            "distribution_id": sa.bindparam("dist"),
            "installs": sa.bindparam("installs"),
            "upgrades": sa.bindparam("upgrades"),
            "uses": sa.literal(1),
        }
    )
    return db.execute(
        incoming.on_conflict_do_update(
            index_elements=[
                "bucket_start",
                "product_id",
                "version_unique_id",
                "distribution_id",
            ],
            set_={
                "installs": (
                    GamespyPtUsageHourly.installs + incoming.excluded.installs
                ),
                "upgrades": (
                    GamespyPtUsageHourly.upgrades + incoming.excluded.upgrades
                ),
                "uses": (GamespyPtUsageHourly.uses + sa.literal(1)),
            },
        ).execution_options(dml_strategy="orm"),
        params,
    )


def select_pt_usage_state(db: Session, params):
    return db.scalar(
        sa.select(GamespyPtUsageState.current_version)
        .select_from(GamespyPtUsageState)
        .where(
            sa.and_(
                (GamespyPtUsageState.product_id == sa.bindparam("product")),
                (GamespyPtUsageState.user_identity == sa.bindparam("identity")),
            )
        )
        .with_for_update(),
        params,
    )


def insert_pt_usage_state(db: Session, params):
    incoming = pg.insert(GamespyPtUsageState).values(
        {
            "product_id": sa.bindparam("product"),
            "user_identity": sa.bindparam("identity"),
            "current_version": sa.bindparam("version"),
            "current_distribution_id": sa.bindparam("dist"),
            "first_seen": sa.bindparam("ts"),
            "last_seen": sa.bindparam("ts"),
        }
    )
    return db.execute(
        incoming.on_conflict_do_update(
            index_elements=["product_id", "user_identity"],
            set_={
                "current_version": incoming.excluded.current_version,
                "current_distribution_id": incoming.excluded.current_distribution_id,
                "last_seen": sa.func.greatest(
                    GamespyPtUsageState.last_seen, incoming.excluded.last_seen
                ),
            },
        ).execution_options(dml_strategy="orm"),
        params,
    )


def with_pt_current_versions(db: Session, params):
    target_cte = (
        sa.select(
            GamespyPtCurrentVersions.product_id,
            GamespyPtCurrentVersions.version_unique_id,
        )
        .select_from(GamespyPtCurrentVersions)
        .where(
            sa.and_(
                (GamespyPtCurrentVersions.product_id == sa.bindparam("product")),
                sa.or_(
                    GamespyPtCurrentVersions.any_distribution,
                    (GamespyPtCurrentVersions.distribution_id == sa.bindparam("dist")),
                ),
            )
        )
        .order_by(GamespyPtCurrentVersions.any_distribution)
        .limit(sa.literal(1))
        .cte("target")
    )
    t_ref = target_cte.alias("t")
    v_alias = aliased(GamespyPtVersions, name="v")
    return db.execute(
        sa.select(
            GamespyPtPatchRoutes.mandatory,
            GamespyPtPatchRoutes.file_id,
            GamespyPtPatchRoutes.download_url,
            sa.func.coalesce(
                sa.func.nullif(v_alias.display_name, sa.literal("")),
                GamespyPtPatchRoutes.end_version,
            ).label("title"),
        )
        .select_from(
            sa.join(
                sa.join(
                    sa.join(
                        sa.join(
                            t_ref,
                            GamespyPtProducts,
                            t_ref.c.product_id == GamespyPtProducts.product_id,
                        ),
                        GamespyPtVersions,
                        sa.and_(
                            (GamespyPtVersions.product_id == t_ref.c.product_id),
                            (
                                GamespyPtVersions.version_unique_id
                                == sa.bindparam("version")
                            ),
                        ),
                    ),
                    v_alias,
                    sa.and_(
                        (v_alias.product_id == t_ref.c.product_id),
                        (v_alias.version_unique_id == t_ref.c.version_unique_id),
                    ),
                    isouter=True,
                ),
                GamespyPtPatchRoutes,
                sa.and_(
                    (GamespyPtPatchRoutes.product_id == t_ref.c.product_id),
                    (GamespyPtPatchRoutes.end_version == t_ref.c.version_unique_id),
                ),
            )
        )
        .where(
            sa.and_(
                GamespyPtProducts.enabled,
                sa.not_(GamespyPtVersions.internal),
                GamespyPtPatchRoutes.enabled,
                (GamespyPtPatchRoutes.end_version != sa.bindparam("version")),
                sa.or_(
                    GamespyPtPatchRoutes.any_start_version,
                    (GamespyPtPatchRoutes.start_version == sa.bindparam("version")),
                ),
                sa.or_(
                    GamespyPtPatchRoutes.any_distribution,
                    (GamespyPtPatchRoutes.distribution_id == sa.bindparam("dist")),
                ),
            )
        )
        .order_by(
            GamespyPtPatchRoutes.any_start_version,
            GamespyPtPatchRoutes.any_distribution,
            GamespyPtPatchRoutes.route_id,
        )
        .limit(sa.literal(1)),
        params,
    )
