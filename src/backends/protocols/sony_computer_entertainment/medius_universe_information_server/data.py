import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

from backends.library.database.protocols.sony_computer_entertainment import (
    SceDmeClients,
    SceMasAccounts,
    SceMlsGameWorlds,
    SceMuisAnnouncements,
    SceMuisClanMembers,
    SceMuisClans,
    SceMuisPlayerStats,
    SceMuisUniverses,
)


def select_muis_player_stats(db: Session, _COLUMNS, app, params):
    stat = getattr(SceMuisPlayerStats, _COLUMNS[app])
    return db.scalar(
        sa.select(stat)
        .select_from(SceMuisPlayerStats)
        .where(SceMuisPlayerStats.accountid == sa.bindparam("id")),
        params,
    )


def insert_muis_player_stats(db: Session, column, params):
    incoming = pg.insert(SceMuisPlayerStats).from_select(
        ["accountid", column, "updated_at"],
        sa.select(
            SceMasAccounts.accountid,
            sa.bindparam("stats"),
            sa.cast(sa.extract("epoch", sa.func.now()), sa.BigInteger),
        )
        .select_from(SceMasAccounts)
        .where(SceMasAccounts.accountid == sa.bindparam("id")),
        include_defaults=False,
    )
    return db.scalar(
        incoming.on_conflict_do_update(
            index_elements=["accountid"],
            set_={
                column: incoming.excluded[column],
                "updated_at": incoming.excluded.updated_at,
            },
        )
        .returning(SceMuisPlayerStats.accountid)
        .execution_options(dml_strategy="orm"),
        params,
    )


def with_muis_player_stats(db: Session, column, params):
    stat = getattr(SceMuisPlayerStats, column)
    ranked_cte = (
        sa.select(
            SceMuisPlayerStats.accountid,
            SceMasAccounts.username.label("account_name"),
            stat[sa.bindparam("idx", type_=sa.Integer)].label("stat_value"),
            sa.func.row_number()
            .over(
                order_by=[
                    stat[sa.bindparam("idx", type_=sa.Integer)].desc(),
                    SceMuisPlayerStats.accountid,
                ]
            )
            .label("rank"),
        )
        .select_from(
            sa.join(
                SceMuisPlayerStats,
                SceMasAccounts,
                SceMuisPlayerStats.accountid == SceMasAccounts.accountid,
            )
        )
        .where(
            sa.func.array_length(stat, sa.literal(1))
            >= sa.bindparam("idx", type_=sa.Integer)
        )
        .cte("ranked")
    )
    bounds_cte = (
        sa.select(
            sa.func.count().label("total"),
            sa.case(
                (
                    sa.cast(sa.bindparam("account"), sa.Integer).is_(None),
                    sa.bindparam("start"),
                ),
                else_=sa.select(
                    sa.func.greatest((ranked_cte.c.rank - sa.literal(4)), sa.literal(1))
                )
                .select_from(ranked_cte)
                .where(ranked_cte.c.accountid == sa.bindparam("account"))
                .scalar_subquery(),
            ).label("first_rank"),
        )
        .select_from(ranked_cte)
        .cte("bounds")
    )
    return db.execute(
        sa.select(
            bounds_cte.c.total,
            bounds_cte.c.first_rank,
            ranked_cte.c.accountid,
            ranked_cte.c.account_name,
            ranked_cte.c.stat_value,
            ranked_cte.c.rank,
        )
        .select_from(
            sa.join(
                bounds_cte,
                ranked_cte,
                sa.and_(
                    (ranked_cte.c.rank >= bounds_cte.c.first_rank),
                    (
                        ranked_cte.c.rank
                        < (bounds_cte.c.first_rank + sa.bindparam("size"))
                    ),
                ),
                isouter=True,
            )
        )
        .order_by(ranked_cte.c.rank),
        params,
    )


def select_muis_clan_members(db: Session, params):
    return db.execute(
        sa.select(
            SceMuisClanMembers.accountid,
            SceMasAccounts.username.label("account_name"),
            SceMuisClanMembers.joined_at,
        )
        .select_from(
            sa.join(
                SceMuisClanMembers,
                SceMasAccounts,
                SceMuisClanMembers.accountid == SceMasAccounts.accountid,
            )
        )
        .where(SceMuisClanMembers.clan_id == sa.bindparam("clan"))
        .order_by(SceMuisClanMembers.joined_at, SceMuisClanMembers.accountid),
        params,
    )


def select_mas_accounts(db: Session, params):
    return db.execute(
        sa.select(SceMasAccounts.accountid, SceMasAccounts.username)
        .select_from(SceMasAccounts)
        .where(SceMasAccounts.accountid == sa.bindparam("id")),
        params,
    )


def select_mas_accounts_http(db: Session, params):
    return db.execute(
        sa.select(SceMasAccounts.accountid, SceMasAccounts.username)
        .select_from(SceMasAccounts)
        .where(SceMasAccounts.username == sa.bindparam("name")),
        params,
    )


def select_muis_clan_members_http(db: Session, params):
    return db.execute(
        sa.select(
            SceMuisClans.clanid.label("clan_id"),
            SceMuisClans.app_id,
            SceMuisClans.name,
            SceMuisClans.leader_accountid,
            SceMuisClans.created_at,
            sa.select(sa.func.count())
            .select_from(SceMuisClanMembers)
            .where(SceMuisClanMembers.clan_id == SceMuisClans.clanid)
            .scalar_subquery()
            .label("member_count"),
        )
        .select_from(SceMuisClans)
        .where(SceMuisClans.clanid == sa.bindparam("clan")),
        params,
    )


def select_mls_game_worlds(db: Session, params):
    return db.execute(
        sa.select(
            sa.func.count().filter(SceMlsGameWorlds.status == sa.literal("active")),
            sa.func.coalesce(
                sa.func.sum(SceMlsGameWorlds.player_count).filter(
                    SceMlsGameWorlds.status != sa.literal("closed")
                ),
                sa.literal(0),
            ),
        )
        .select_from(SceMlsGameWorlds)
        .where(SceMlsGameWorlds.app_id == sa.bindparam("app")),
        params,
    )


def select_dme_clients(db: Session, params):
    return db.execute(
        sa.select(sa.func.count(sa.distinct(SceDmeClients.world_id)), sa.func.count())
        .select_from(SceDmeClients)
        .where(
            sa.and_(
                (SceDmeClients.app_id == sa.bindparam("app")),
                SceDmeClients.ready,
                SceDmeClients.world_id.is_not(None),
            )
        ),
        params,
    )


def select_muis_announcements(db: Session, params):
    return db.execute(
        sa.select(
            SceMuisAnnouncements.announcement_id,
            SceMuisAnnouncements.app_id,
            SceMuisAnnouncements.body,
            SceMuisAnnouncements.created_at,
        )
        .select_from(SceMuisAnnouncements)
        .where(
            sa.and_(
                SceMuisAnnouncements.enabled,
                (SceMuisAnnouncements.app_id == sa.bindparam("id")),
            )
        )
        .order_by(SceMuisAnnouncements.announcement_id.desc()),
        params,
    )


def insert_muis_universes(db: Session, params):
    return db.execute(
        pg.insert(SceMuisUniverses)
        .from_select(
            [
                "app_id",
                "name",
                "description",
                "endpoint",
                "port",
                "svo_url",
                "max_users",
            ],
            sa.select(
                sa.bindparam("app"),
                sa.bindparam("name"),
                sa.bindparam("description"),
                sa.bindparam("host"),
                sa.bindparam("port"),
                sa.bindparam("url"),
                sa.bindparam("max_users"),
            ).where(
                sa.not_(
                    sa.select(sa.literal(1))
                    .select_from(SceMuisUniverses)
                    .where(SceMuisUniverses.app_id == sa.bindparam("app"))
                    .exists()
                )
            ),
            include_defaults=False,
        )
        .on_conflict_do_nothing()
        .execution_options(dml_strategy="orm"),
        params,
    )


def select_muis_universes(db: Session, params):
    return db.execute(
        sa.select(
            SceMuisUniverses.universe_rowid,
            SceMuisUniverses.app_id,
            SceMuisUniverses.universe_id,
            SceMuisUniverses.name,
            SceMuisUniverses.description,
            SceMuisUniverses.endpoint,
            SceMuisUniverses.port,
            SceMuisUniverses.svo_url,
            SceMuisUniverses.extended_info,
            SceMuisUniverses.max_users,
            SceMuisUniverses.enabled,
        )
        .select_from(SceMuisUniverses)
        .where(
            sa.and_(
                (SceMuisUniverses.app_id == sa.bindparam("app")),
                SceMuisUniverses.enabled,
            )
        )
        .order_by(SceMuisUniverses.universe_rowid),
        params,
    )
