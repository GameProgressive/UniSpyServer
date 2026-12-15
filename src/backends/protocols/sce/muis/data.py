from sqlalchemy import text
from sqlalchemy.orm import Session


def select_muis_player_stats(db: Session, _COLUMNS, app, params):
    return db.scalar(
        text(f"SELECT {_COLUMNS[app]} FROM sce.muis_player_stats WHERE accountid=:id"),
        params,
    )


def insert_muis_player_stats(db: Session, column, params):
    return db.scalar(
        text(f"""INSERT INTO sce.muis_player_stats(accountid,{column},updated_at)
            SELECT accountid,:stats,extract(epoch from now())::bigint FROM sce.mas_accounts WHERE accountid=:id
            ON CONFLICT(accountid) DO UPDATE SET {column}=excluded.{column},updated_at=excluded.updated_at
            RETURNING accountid"""),
        params,
    )


def with_muis_player_stats(db: Session, column, params):
    return db.execute(
        text(f"""
        WITH ranked AS (
            SELECT accountid,username AS account_name,({column})[:idx] AS stat_value,
                row_number() OVER (ORDER BY ({column})[:idx] DESC,accountid) AS rank
            FROM sce.muis_player_stats JOIN sce.mas_accounts USING(accountid)
            WHERE array_length({column},1)>=:idx
        ), bounds AS (
            SELECT count(*) AS total,
                CASE WHEN CAST(:account AS integer) IS NULL THEN :start
                    ELSE (SELECT greatest(rank-4,1) FROM ranked WHERE accountid=:account)
                END AS first_rank
            FROM ranked
        )
        SELECT * FROM bounds LEFT JOIN ranked
          ON rank>=first_rank AND rank<first_rank+:size ORDER BY rank"""),
        params,
    )


def select_muis_clan_members(db: Session, params):
    return db.execute(
        text("""SELECT accountid,username AS account_name,joined_at
                FROM sce.muis_clan_members JOIN sce.mas_accounts USING(accountid)
                WHERE clan_id=:clan ORDER BY joined_at,accountid"""),
        params,
    )


def select_mas_accounts(db: Session, params):
    return db.execute(
        text("SELECT accountid,username FROM sce.mas_accounts WHERE accountid=:id"),
        params,
    )


def select_mas_accounts_http(db: Session, params):
    return db.execute(
        text("SELECT accountid,username FROM sce.mas_accounts WHERE username=:name"),
        params,
    )


def select_muis_clan_members_http(db: Session, params):
    return db.execute(
        text("""SELECT clanid AS clan_id,app_id,name,leader_accountid,created_at,
                      (SELECT count(*) FROM sce.muis_clan_members WHERE clan_id=clanid) AS member_count
                      FROM sce.muis_clans WHERE clanid=:clan"""),
        params,
    )


def select_mls_game_worlds(db: Session, params):
    return db.execute(
        text("""SELECT count(*) FILTER(WHERE status=2),
           coalesce(sum(player_count) FILTER(WHERE status<>3),0)
           FROM sce.mls_game_worlds WHERE app_id=:app"""),
        params,
    )


def select_dme_clients(db: Session, params):
    return db.execute(
        text("""SELECT count(DISTINCT world_id),count(*) FROM sce.dme_clients
                      WHERE app_id=:app AND ready AND world_id IS NOT NULL"""),
        params,
    )


def select_muis_announcements(db: Session, params):
    return db.execute(
        text("""SELECT announcement_id,app_id,body,created_at
           FROM sce.muis_announcements WHERE enabled AND app_id=:id ORDER BY announcement_id DESC"""),
        params,
    )


def insert_muis_universes(db: Session, params):
    return db.execute(
        text("""INSERT INTO sce.muis_universes
             (app_id,name,description,endpoint,port,svo_url,max_users)
             SELECT :app,:name,:description,:host,:port,:url,:max_users
             WHERE NOT EXISTS (SELECT 1 FROM sce.muis_universes WHERE app_id=:app)
             ON CONFLICT DO NOTHING"""),
        params,
    )


def select_muis_universes(db: Session, params):
    return db.execute(
        text("""SELECT * FROM sce.muis_universes
          WHERE app_id=:app AND enabled ORDER BY universe_rowid"""),
        params,
    )
