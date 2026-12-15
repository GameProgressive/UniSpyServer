from sqlalchemy import text
from sqlalchemy.orm import Session


def with_bfmc_clans(db: Session, params):
    return db.execute(
        text("""
       WITH ranked AS (
         SELECT *, row_number() OVER (
             ORDER BY rating DESC,wins DESC,losses DESC,draws DESC,clanid
         ) AS place FROM gamespy.bfmc_clans
       ), bounds AS (
         SELECT CASE WHEN CAST(:around AS integer) IS NULL THEN :start
            ELSE (SELECT greatest(1,place-4) FROM ranked WHERE clanid=:around)
         END AS first_rank
       )
       SELECT * FROM ranked,bounds WHERE place>=first_rank ORDER BY place LIMIT :size"""),
        params,
    )


def select_bfmc_clan_members(db: Session, params):
    return db.execute(
        text("""
        SELECT c.*,(SELECT count(*) FROM gamespy.bfmc_clan_members WHERE clanid=c.clanid) AS n
        FROM gamespy.bfmc_clans c
        WHERE c.clanid=:id OR name=:name OR tag=:name
           OR clanid=(SELECT clanid FROM gamespy.bfmc_clan_members WHERE profileid=:pid)
        ORDER BY (c.clanid=:id) DESC,(name=:name OR tag=:name) DESC,clanid LIMIT 1
    """),
        params,
    )


def select_bfmc_clans(db: Session, params):
    return db.execute(
        text("""
        SELECT profileid,rank FROM gamespy.bfmc_clans LEFT JOIN gamespy.bfmc_clan_members USING(clanid)
        WHERE clanid=:id ORDER BY profileid LIMIT 257"""),
        params,
    )


def insert_bfmc_clans(db: Session, params):
    return db.scalar(
        text("""INSERT INTO gamespy.bfmc_clans(name,tag,homepage,info,region)
                    VALUES(:name,:tag,:homepage,:info,:region)
                    ON CONFLICT DO NOTHING RETURNING clanid"""),
        params,
    )


def insert_bfmc_clan_members(db: Session, params):
    return db.execute(
        text(
            "INSERT INTO gamespy.bfmc_clan_members(profileid,clanid,rank) VALUES(:id,:clan,0)"
        ),
        params,
    )


def select_profiles(db: Session, params):
    return db.scalar(
        text("""SELECT true FROM gamespy.profiles p JOIN gamespy.users u ON p.user_id=u.id
           WHERE p.id=:pid AND NOT u.banned AND NOT u.deleted
           AND EXISTS(SELECT 1 FROM gamespy.subprofiles s WHERE s.profile_id=p.id AND namespace_id=:ns)"""),
        params,
    )


def select_bfmc_clan_members_mutate(db: Session, params):
    return db.scalar(
        text("SELECT clanid FROM gamespy.bfmc_clan_members WHERE profileid=:id"), params
    )


def select_mutate(db: Session, params):
    return db.execute(
        text("SELECT pg_advisory_xact_lock(hashtext('gamespy.bfmc'),:id)"), params
    )


def select_bfmc_clans_mutate(db: Session, params):
    return db.scalar(
        text("SELECT clanid FROM gamespy.bfmc_clans WHERE clanid=:id FOR UPDATE"),
        params,
    )


def select_bfmc_clan_members_2(db: Session, params):
    return db.execute(
        text("""SELECT profileid,rank
         FROM gamespy.bfmc_clan_members WHERE clanid=:id LIMIT 257"""),
        params,
    )


def delete_bfmc_clans(db: Session, params):
    return db.execute(text("DELETE FROM gamespy.bfmc_clans WHERE clanid=:id"), params)


def update_bfmc_clans(db: Session, params):
    return db.execute(
        text("""UPDATE gamespy.bfmc_clans SET tag=coalesce(:tag,tag),homepage=coalesce(:homepage,homepage),
                       info=coalesce(:info,info),region=coalesce(:region,region) WHERE clanid=:id"""),
        params,
    )


def insert_bfmc_clan_members_mutate(db: Session, params):
    return db.scalar(
        text("""INSERT INTO gamespy.bfmc_clan_members(clanid,profileid)
             VALUES(:clan,:target) ON CONFLICT DO NOTHING RETURNING profileid"""),
        params,
    )


def update_bfmc_clan_members(db: Session, params):
    return db.execute(
        text(
            "UPDATE gamespy.bfmc_clan_members SET rank=:rank WHERE clanid=:id AND profileid=:pid"
        ),
        params,
    )


def update_bfmc_clan_members_mutate(db: Session, params):
    return db.execute(
        text(
            "UPDATE gamespy.bfmc_clan_members SET rank=1 WHERE clanid=:id AND profileid=:pid"
        ),
        params,
    )


def delete_bfmc_clan_members(db: Session, params):
    return db.execute(
        text(
            "DELETE FROM gamespy.bfmc_clan_members WHERE clanid=:id AND profileid=:pid"
        ),
        params,
    )


def select_bfmc_player_stats(db: Session, params):
    return db.execute(
        text("SELECT * FROM gamespy.bfmc_player_stats WHERE profileid=:pid"), params
    )


def with_bfmc_player_stats(db: Session, order, value, params):
    return db.execute(
        text(f"""
        WITH ranked AS (
            SELECT profileid,nick,rank,pph,score,({value}) AS stat,
              row_number() OVER (ORDER BY {order},profileid) AS place
            FROM gamespy.bfmc_player_stats
            JOIN LATERAL (
                SELECT unique_nick AS nick FROM gamespy.subprofiles
                WHERE profile_id=profileid AND namespace_id=:ns AND unique_nick IS NOT NULL
                ORDER BY id LIMIT 1
            ) AS names ON true
            WHERE NOT :subset OR profileid=ANY(CAST(:ids AS integer[]))
        ), bounds AS (
            SELECT CASE WHEN CAST(:around AS integer) IS NULL THEN 1
                ELSE (SELECT greatest(1,place-4) FROM ranked WHERE profileid=:around)
                END AS first_rank
        )
        SELECT ranked.* FROM ranked,bounds WHERE place>=first_rank ORDER BY place LIMIT 10"""),
        params,
    )


def select_black_list(db: Session, params):
    return db.scalars(
        text("""SELECT CASE WHEN profile_id=:actor THEN target_id ELSE profile_id END
                  FROM gamespy.black_list WHERE namespace_id=:ns AND (profile_id=:actor OR target_id=:actor)"""),
        params,
    )
