import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

from backends.library.database.gamespy import Blacklist, Profiles, SubProfiles, Users
from backends.library.database.protocols.gamespy import (
    GamespyBfmcClanMembers,
    GamespyBfmcClans,
    GamespyBfmcPlayerStats,
)


def with_bfmc_clans(db: Session, params):
    ranked_cte = (
        sa.select(
            GamespyBfmcClans.clanid,
            GamespyBfmcClans.name,
            GamespyBfmcClans.tag,
            GamespyBfmcClans.homepage,
            GamespyBfmcClans.info,
            GamespyBfmcClans.region,
            GamespyBfmcClans.rating,
            GamespyBfmcClans.wins,
            GamespyBfmcClans.losses,
            GamespyBfmcClans.draws,
            GamespyBfmcClans.created_at,
            sa.func.row_number()
            .over(
                order_by=[
                    GamespyBfmcClans.rating.desc(),
                    GamespyBfmcClans.wins.desc(),
                    GamespyBfmcClans.losses.desc(),
                    GamespyBfmcClans.draws.desc(),
                    GamespyBfmcClans.clanid,
                ]
            )
            .label("place"),
        )
        .select_from(GamespyBfmcClans)
        .cte("ranked")
    )
    bounds_cte = sa.select(
        sa.case(
            (
                sa.cast(sa.bindparam("around"), sa.Integer).is_(None),
                sa.bindparam("start"),
            ),
            else_=sa.select(
                sa.func.greatest(sa.literal(1), (ranked_cte.c.place - sa.literal(4)))
            )
            .select_from(ranked_cte)
            .where(ranked_cte.c.clanid == sa.bindparam("around"))
            .scalar_subquery(),
        ).label("first_rank")
    ).cte("bounds")
    return db.execute(
        sa.select(
            ranked_cte.c.clanid,
            ranked_cte.c.name,
            ranked_cte.c.tag,
            ranked_cte.c.homepage,
            ranked_cte.c.info,
            ranked_cte.c.region,
            ranked_cte.c.rating,
            ranked_cte.c.wins,
            ranked_cte.c.losses,
            ranked_cte.c.draws,
            ranked_cte.c.created_at,
            ranked_cte.c.place,
            bounds_cte.c.first_rank,
        )
        .select_from(ranked_cte, bounds_cte)
        .where(ranked_cte.c.place >= bounds_cte.c.first_rank)
        .order_by(ranked_cte.c.place)
        .limit(sa.bindparam("size")),
        params,
    )


def select_bfmc_clan_members(db: Session, params):
    return db.execute(
        sa.select(
            GamespyBfmcClans.clanid,
            GamespyBfmcClans.name,
            GamespyBfmcClans.tag,
            GamespyBfmcClans.homepage,
            GamespyBfmcClans.info,
            GamespyBfmcClans.region,
            GamespyBfmcClans.rating,
            GamespyBfmcClans.wins,
            GamespyBfmcClans.losses,
            GamespyBfmcClans.draws,
            GamespyBfmcClans.created_at,
            sa.select(sa.func.count())
            .select_from(GamespyBfmcClanMembers)
            .where(GamespyBfmcClanMembers.clanid == GamespyBfmcClans.clanid)
            .scalar_subquery()
            .label("n"),
        )
        .select_from(GamespyBfmcClans)
        .where(
            sa.or_(
                (GamespyBfmcClans.clanid == sa.bindparam("id")),
                (GamespyBfmcClans.name == sa.bindparam("name")),
                (GamespyBfmcClans.tag == sa.bindparam("name")),
                (
                    GamespyBfmcClans.clanid
                    == sa.select(GamespyBfmcClanMembers.clanid)
                    .select_from(GamespyBfmcClanMembers)
                    .where(GamespyBfmcClanMembers.profileid == sa.bindparam("pid"))
                    .scalar_subquery()
                ),
            )
        )
        .order_by(
            (GamespyBfmcClans.clanid == sa.bindparam("id")).desc(),
            sa.or_(
                (GamespyBfmcClans.name == sa.bindparam("name")),
                (GamespyBfmcClans.tag == sa.bindparam("name")),
            ).desc(),
            GamespyBfmcClans.clanid,
        )
        .limit(sa.literal(1)),
        params,
    )


def select_bfmc_clans(db: Session, params):
    return db.execute(
        sa.select(GamespyBfmcClanMembers.profileid, GamespyBfmcClanMembers.rank)
        .select_from(
            sa.join(
                GamespyBfmcClans,
                GamespyBfmcClanMembers,
                GamespyBfmcClans.clanid == GamespyBfmcClanMembers.clanid,
                isouter=True,
            )
        )
        .where(GamespyBfmcClans.clanid == sa.bindparam("id"))
        .order_by(GamespyBfmcClanMembers.profileid)
        .limit(sa.literal(257)),
        params,
    )


def insert_bfmc_clans(db: Session, params):
    return db.scalar(
        pg.insert(GamespyBfmcClans)
        .values(
            {
                "name": sa.bindparam("name"),
                "tag": sa.bindparam("tag"),
                "homepage": sa.bindparam("homepage"),
                "info": sa.bindparam("info"),
                "region": sa.bindparam("region"),
            }
        )
        .on_conflict_do_nothing()
        .returning(GamespyBfmcClans.clanid)
        .execution_options(dml_strategy="orm"),
        params,
    )


def insert_bfmc_clan_members(db: Session, params):
    return db.execute(
        pg.insert(GamespyBfmcClanMembers)
        .values(
            {
                "profileid": sa.bindparam("id"),
                "clanid": sa.bindparam("clan"),
                "rank": sa.literal(0),
            }
        )
        .execution_options(dml_strategy="orm"),
        params,
    )


def select_profiles(db: Session, params):
    return db.scalar(
        sa.select(sa.true())
        .select_from(sa.join(Profiles, Users, (Profiles.user_id == Users.id)))
        .where(
            sa.and_(
                (Profiles.id == sa.bindparam("pid")),
                sa.not_(Users.banned),
                sa.not_(Users.deleted),
                sa.select(sa.literal(1))
                .select_from(SubProfiles)
                .where(
                    sa.and_(
                        (SubProfiles.profile_id == Profiles.id),
                        (SubProfiles.namespace_id == sa.bindparam("ns")),
                    )
                )
                .exists(),
            )
        ),
        params,
    )


def select_bfmc_clan_members_mutate(db: Session, params):
    return db.scalar(
        sa.select(GamespyBfmcClanMembers.clanid)
        .select_from(GamespyBfmcClanMembers)
        .where(GamespyBfmcClanMembers.profileid == sa.bindparam("id")),
        params,
    )


def select_mutate(db: Session, params):
    return db.execute(
        sa.select(
            sa.func.pg_advisory_xact_lock(
                sa.func.hashtext(sa.literal("gamespy.bfmc")), sa.bindparam("id")
            )
        ),
        params,
    )


def select_bfmc_clans_mutate(db: Session, params):
    return db.scalar(
        sa.select(GamespyBfmcClans.clanid)
        .select_from(GamespyBfmcClans)
        .where(GamespyBfmcClans.clanid == sa.bindparam("id"))
        .with_for_update(),
        params,
    )


def select_bfmc_clan_members_2(db: Session, params):
    return db.execute(
        sa.select(GamespyBfmcClanMembers.profileid, GamespyBfmcClanMembers.rank)
        .select_from(GamespyBfmcClanMembers)
        .where(GamespyBfmcClanMembers.clanid == sa.bindparam("id"))
        .limit(sa.literal(257)),
        params,
    )


def delete_bfmc_clans(db: Session, params):
    return db.execute(
        sa.delete(GamespyBfmcClans)
        .where(GamespyBfmcClans.clanid == sa.bindparam("id"))
        .execution_options(synchronize_session=False),
        params,
    )


def update_bfmc_clans(db: Session, params):
    return db.execute(
        sa.update(GamespyBfmcClans)
        .values(
            {
                "tag": sa.func.coalesce(params["tag"], GamespyBfmcClans.tag),
                "homepage": sa.func.coalesce(
                    params["homepage"], GamespyBfmcClans.homepage
                ),
                "info": sa.func.coalesce(params["info"], GamespyBfmcClans.info),
                "region": sa.func.coalesce(params["region"], GamespyBfmcClans.region),
            }
        )
        .where(GamespyBfmcClans.clanid == params["id"])
        .execution_options(synchronize_session=False)
    )


def insert_bfmc_clan_members_mutate(db: Session, params):
    return db.scalar(
        pg.insert(GamespyBfmcClanMembers)
        .values({"clanid": sa.bindparam("clan"), "profileid": sa.bindparam("target")})
        .on_conflict_do_nothing()
        .returning(GamespyBfmcClanMembers.profileid)
        .execution_options(dml_strategy="orm"),
        params,
    )


def update_bfmc_clan_members(db: Session, params):
    return db.execute(
        sa.update(GamespyBfmcClanMembers)
        .values({"rank": params["rank"]})
        .where(
            sa.and_(
                (GamespyBfmcClanMembers.clanid == params["id"]),
                (GamespyBfmcClanMembers.profileid == params["pid"]),
            )
        )
        .execution_options(synchronize_session=False)
    )


def update_bfmc_clan_members_mutate(db: Session, params):
    return db.execute(
        sa.update(GamespyBfmcClanMembers)
        .values({"rank": sa.literal(1)})
        .where(
            sa.and_(
                (GamespyBfmcClanMembers.clanid == params["id"]),
                (GamespyBfmcClanMembers.profileid == params["pid"]),
            )
        )
        .execution_options(synchronize_session=False)
    )


def delete_bfmc_clan_members(db: Session, params):
    return db.execute(
        sa.delete(GamespyBfmcClanMembers)
        .where(
            sa.and_(
                (GamespyBfmcClanMembers.clanid == sa.bindparam("id")),
                (GamespyBfmcClanMembers.profileid == sa.bindparam("pid")),
            )
        )
        .execution_options(synchronize_session=False),
        params,
    )


def select_bfmc_player_stats(db: Session, params):
    return db.execute(
        sa.select(
            GamespyBfmcPlayerStats.profileid,
            GamespyBfmcPlayerStats.score,
            GamespyBfmcPlayerStats.rank,
            GamespyBfmcPlayerStats.pph,
            GamespyBfmcPlayerStats.kills,
            GamespyBfmcPlayerStats.deaths,
            GamespyBfmcPlayerStats.suicides,
            GamespyBfmcPlayerStats.time,
            GamespyBfmcPlayerStats.lavd,
            GamespyBfmcPlayerStats.mavd,
            GamespyBfmcPlayerStats.havd,
            GamespyBfmcPlayerStats.hed,
            GamespyBfmcPlayerStats.pld,
            GamespyBfmcPlayerStats.bod,
            GamespyBfmcPlayerStats.k1,
            GamespyBfmcPlayerStats.s1,
            GamespyBfmcPlayerStats.k2,
            GamespyBfmcPlayerStats.s2,
            GamespyBfmcPlayerStats.k3,
            GamespyBfmcPlayerStats.s3,
            GamespyBfmcPlayerStats.k4,
            GamespyBfmcPlayerStats.s4,
            GamespyBfmcPlayerStats.k5,
            GamespyBfmcPlayerStats.s5,
            GamespyBfmcPlayerStats.tk,
            GamespyBfmcPlayerStats.medals,
            GamespyBfmcPlayerStats.ttb,
            GamespyBfmcPlayerStats.mv,
            GamespyBfmcPlayerStats.ngp,
        )
        .select_from(GamespyBfmcPlayerStats)
        .where(GamespyBfmcPlayerStats.profileid == sa.bindparam("pid")),
        params,
    )


def with_bfmc_player_stats(db: Session, order, value, params):
    names = (
        sa.select(SubProfiles.unique_nick.label("nick"))
        .select_from(SubProfiles)
        .where(
            sa.and_(
                (SubProfiles.profile_id == GamespyBfmcPlayerStats.profileid),
                (SubProfiles.namespace_id == sa.bindparam("ns")),
                SubProfiles.unique_nick.is_not(None),
            )
        )
        .order_by(SubProfiles.id)
        .limit(sa.literal(1))
        .lateral("names")
    )
    ranked_cte = (
        sa.select(
            GamespyBfmcPlayerStats.profileid,
            names.c.nick,
            GamespyBfmcPlayerStats.rank,
            GamespyBfmcPlayerStats.pph,
            GamespyBfmcPlayerStats.score,
            value.label("stat"),
            sa.func.row_number()
            .over(order_by=[*order, GamespyBfmcPlayerStats.profileid])
            .label("place"),
        )
        .select_from(sa.join(GamespyBfmcPlayerStats, names, sa.true()))
        .where(
            sa.or_(
                sa.not_(sa.bindparam("subset")),
                (
                    GamespyBfmcPlayerStats.profileid
                    == sa.any_(sa.cast(sa.bindparam("ids"), sa.ARRAY(sa.Integer)))
                ),
            )
        )
        .cte("ranked")
    )
    bounds_cte = sa.select(
        sa.case(
            (sa.cast(sa.bindparam("around"), sa.Integer).is_(None), sa.literal(1)),
            else_=sa.select(
                sa.func.greatest(sa.literal(1), (ranked_cte.c.place - sa.literal(4)))
            )
            .select_from(ranked_cte)
            .where(ranked_cte.c.profileid == sa.bindparam("around"))
            .scalar_subquery(),
        ).label("first_rank")
    ).cte("bounds")
    return db.execute(
        sa.select(
            ranked_cte.c.profileid,
            ranked_cte.c.nick,
            ranked_cte.c.rank,
            ranked_cte.c.pph,
            ranked_cte.c.score,
            ranked_cte.c.stat,
            ranked_cte.c.place,
        )
        .select_from(ranked_cte, bounds_cte)
        .where(ranked_cte.c.place >= bounds_cte.c.first_rank)
        .order_by(ranked_cte.c.place)
        .limit(sa.literal(10)),
        params,
    )


def select_black_list(db: Session, params):
    return db.scalars(
        sa.select(
            sa.case(
                ((Blacklist.profile_id == sa.bindparam("actor")), Blacklist.target_id),
                else_=Blacklist.profile_id,
            )
        )
        .select_from(Blacklist)
        .where(
            sa.and_(
                (Blacklist.namespace_id == sa.bindparam("ns")),
                sa.or_(
                    (Blacklist.profile_id == sa.bindparam("actor")),
                    (Blacklist.target_id == sa.bindparam("actor")),
                ),
            )
        ),
        params,
    )
