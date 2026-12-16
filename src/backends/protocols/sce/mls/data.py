from sqlalchemy import text
from sqlalchemy.orm import Session


def select_mas_accounts(db: Session, params):
    return db.execute(
        text(
            "SELECT accountid FROM sce.mas_accounts WHERE accountid=:account FOR UPDATE"
        ),
        params,
    )


def select_mls_connections(db: Session, params):
    return db.scalar(
        text(
            "SELECT connection_id FROM sce.mls_connections WHERE accountid=:account FOR UPDATE"
        ),
        params,
    )


def insert_mls_connections(db: Session, params):
    return db.execute(
        text(
            "INSERT INTO sce.mls_connections(accountid,connection_id,app_id,token_hash) VALUES (:account,:id,:app,:token)"
        ),
        params,
    )


def delete_mls_connections(db: Session, params):
    return db.execute(
        text("DELETE FROM sce.mls_connections WHERE accountid=:account"), params
    )


def select_mls_connections_close(db: Session, params):
    return db.scalar(
        text(
            "SELECT accountid FROM sce.mls_connections WHERE connection_id=:id FOR UPDATE"
        ),
        params,
    )


def delete_mls_connections_close(db: Session, params):
    return db.execute(
        text("DELETE FROM sce.mls_connections WHERE connection_id=:id"), params
    )


def select_mls_connections_handle(db: Session, params):
    return db.scalar(
        text(
            "SELECT accountid FROM sce.mls_connections WHERE connection_id=:id FOR UPDATE"
        ),
        params,
    )


def select_create(db: Session):
    return db.execute(text("SELECT pg_advisory_xact_lock(10078, 1)"))


def insert_mls_game_worlds(db: Session, params):
    return db.scalar(
        text("""
        INSERT INTO sce.mls_game_worlds
        (app_id,name,host_accountid,min_players,max_players,game_level,
         player_skill_level,rules_set,gen_field1,gen_field2,gen_field3,
         game_host_type,attributes,game_password)
        SELECT :app,:name,:owner,:minimum,:maximum,:level,:skill,:rules,:g1,:g2,:g3,
               :host,:attrs,:password
        WHERE (SELECT count(*) FROM sce.mls_game_worlds)<4096
          AND (SELECT count(*) FROM sce.mls_game_worlds WHERE app_id=:app)<128
          AND (SELECT count(*) FROM sce.mls_game_worlds WHERE host_accountid=:owner)<16
        RETURNING world_id
    """),
        params,
    )


def select_mls_game_worlds(db: Session, params):
    return db.execute(
        text("""SELECT w.world_id FROM sce.mls_game_worlds w
        JOIN sce.mls_game_world_players p ON p.world_id=w.world_id
        WHERE p.accountid=:account FOR UPDATE OF w"""),
        params,
    )


def delete_mls_game_world_players(db: Session, params):
    return db.scalar(
        text(
            "DELETE FROM sce.mls_game_world_players WHERE accountid=:account RETURNING world_id"
        ),
        params,
    )


def update_mls_game_worlds(db: Session, params):
    return db.execute(
        text(
            "UPDATE sce.mls_game_worlds SET player_count=(SELECT count(*) FROM sce.mls_game_world_players WHERE world_id=:old) WHERE world_id=:old"
        ),
        params,
    )


def select_mls_game_worlds_join(db: Session, params):
    return db.execute(
        text("""
        SELECT world_id,status,game_password,max_players FROM sce.mls_game_worlds
        WHERE app_id=:app AND (world_id=:world OR world_id=(
          SELECT world_id FROM sce.mls_game_world_players WHERE accountid=:account))
        ORDER BY world_id FOR UPDATE
    """),
        params,
    )


def insert_mls_game_world_players(db: Session, params):
    return db.execute(
        text(
            "INSERT INTO sce.mls_game_world_players(world_id,accountid) VALUES(:world,:account)"
        ),
        params,
    )


def update_mls_game_worlds_join(db: Session, params):
    return db.execute(
        text(
            "UPDATE sce.mls_game_worlds SET player_count=:count WHERE world_id=:world"
        ),
        params,
    )


def select_mls_game_world_players(db: Session, params):
    return db.execute(
        text(
            "SELECT count(*),bool_or(accountid=:account) FROM sce.mls_game_world_players WHERE world_id=:world"
        ),
        params,
    )


def update_mls_game_worlds_report(db: Session, params):
    return db.scalar(
        text("""
        UPDATE sce.mls_game_worlds SET status=:status,player_count=:count
        WHERE world_id=:world AND app_id=:app AND host_accountid=:account AND status<>3
        RETURNING world_id
    """),
        params,
    )


def delete_dme_clients(db: Session, params):
    return db.execute(text("DELETE FROM sce.dme_clients WHERE world_id=:world"), params)


def delete_mls_game_world_players_report(db: Session, params):
    return db.execute(
        text("DELETE FROM sce.mls_game_world_players WHERE world_id=:world"), params
    )


def select_mls_game_worlds_listing(db: Session, params):
    return db.execute(
        text("""
        SELECT * FROM sce.mls_game_worlds WHERE app_id=:app
        AND (NOT :extended OR status IN (1,2))
        ORDER BY world_id LIMIT :size OFFSET :offset
    """),
        params,
    )


def select_mls_clans(db: Session, params):
    return db.scalar(
        text("SELECT 1 FROM sce.mls_clans WHERE leader_accountid=:account"), params
    )


def insert_mls_clans(db: Session, params):
    return db.scalar(
        text("""
            INSERT INTO sce.mls_clans (app_id,name,leader_accountid)
            VALUES (:app,:name,:account) ON CONFLICT DO NOTHING RETURNING clan_id
        """),
        params,
    )


def select_mls_clans_clan(db: Session, params):
    return db.execute(
        text("""
        SELECT c.*,a.username,p.channel_id FROM sce.mls_clans c
        JOIN sce.mas_accounts a ON a.accountid=c.leader_accountid
        LEFT JOIN common.mls_channel_players p ON p.accountid=c.leader_accountid
        WHERE c.app_id=:app AND c.leader_accountid=:account
    """),
        params,
    )


def select_mas_accounts_query(db: Session, params):
    return db.scalar(
        text("SELECT username FROM sce.mas_accounts WHERE accountid=:account"), params
    )


def insert_mls_channels(db: Session, params):
    return db.execute(
        text("""
                INSERT INTO common.mls_channels(app_id,name,max_players) VALUES (:app,:name,:size)
                ON CONFLICT (app_id,name) DO NOTHING
            """),
        params,
    )


def select_mls_channels(db: Session, params):
    return db.execute(
        text("""
        SELECT channelid,name,max_players,count(accountid) AS players
        FROM common.mls_channels LEFT JOIN common.mls_channel_players ON channel_id=channelid
        WHERE app_id=:app GROUP BY channelid ORDER BY channelid LIMIT 256
    """),
        params,
    )


def select_mls_channels_join(db: Session, params):
    return db.scalar(
        text(
            "SELECT max_players FROM common.mls_channels WHERE channelid=:lobby AND app_id=:app FOR UPDATE"
        ),
        params,
    )


def select_mls_channel_players(db: Session, params):
    return db.scalar(
        text(
            "SELECT count(*) FROM common.mls_channel_players WHERE channel_id=:lobby AND accountid<>:account"
        ),
        params,
    )


def insert_mls_channel_players(db: Session, params):
    return db.execute(
        text("""
        INSERT INTO common.mls_channel_players(channel_id,accountid) VALUES (:lobby,:account)
        ON CONFLICT(accountid) DO UPDATE SET channel_id=excluded.channel_id,joined_at=excluded.joined_at
    """),
        params,
    )


def select_mls_channels_players(db: Session, params):
    return db.execute(
        text("""
        SELECT c.name,a.accountid,a.username FROM common.mls_channels c
        JOIN common.mls_channel_players p ON p.channel_id=c.channelid
        JOIN sce.mas_accounts a ON a.accountid=p.accountid
        WHERE c.channelid=:lobby AND c.app_id=:app ORDER BY p.joined_at,p.accountid LIMIT 4096
    """),
        params,
    )


def select_mls_connections_chat(db: Session, params):
    # Scope both endpoints to this application. A whisper does not require a lobby.
    return db.execute(
        text("""
        SELECT c.connection_id, c.accountid, a.username
        FROM sce.mls_connections c
        JOIN sce.medius_connections live
          ON live.service='mls' AND live.connection_id=c.connection_id
        JOIN sce.mls_connections sender
          ON sender.accountid=:sender AND sender.app_id=c.app_id
          AND sender.connection_id=:source
        JOIN sce.mas_accounts a ON a.accountid=sender.accountid
        WHERE c.app_id=:app AND (
            (:direct AND c.accountid=:target) OR
            (NOT :direct AND EXISTS (
                SELECT 1 FROM common.mls_channel_players p
                JOIN common.mls_channel_players own ON own.channel_id=p.channel_id
                WHERE own.accountid=sender.accountid AND p.accountid=c.accountid)))
        LIMIT 4096
    """),
        params,
    )
