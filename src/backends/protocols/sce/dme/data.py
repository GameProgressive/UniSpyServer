from sqlalchemy import text
from sqlalchemy.orm import Session


def select_dme_clients(db: Session, params):
    return db.execute(
        text("SELECT count(*) FROM sce.dme_clients WHERE world_id=:world"), params
    )


def insert_dme_clients(db: Session, params):
    return db.execute(
        text("""
        INSERT INTO sce.dme_clients(connection_id,accountid,world_id,app_id,player_id,peer_ip,ready,token_hash)
        VALUES(:connection,:account,:world,:app,:slot,:ip,:ready,:token)
    """),
        params,
    )


def delete_dme_clients(db: Session, params):
    return db.execute(
        text("DELETE FROM sce.dme_clients WHERE connection_id=:old"), params
    )


def select_mls_game_worlds(db: Session, params):
    return db.execute(
        text("""
            SELECT 1 FROM sce.mls_game_worlds w
            WHERE world_id=:world AND app_id=:app AND status<>3
            AND (host_accountid=:account OR EXISTS (
                SELECT 1 FROM sce.mls_game_world_players
                WHERE world_id=w.world_id AND accountid=:account))
            FOR UPDATE
        """),
        params,
    )


def select_dme_clients_admit(db: Session, params):
    return db.execute(
        text(
            "SELECT player_id,accountid,connection_id FROM sce.dme_clients WHERE world_id=:world"
        ),
        params,
    )


def select_dme_clients_deliver(db: Session, params):
    return db.execute(
        text("""
        SELECT connection_id,player_id,udp_ip,udp_port FROM sce.dme_clients
        WHERE world_id=:world AND ready AND token_hash IN (SELECT token_hash FROM sce.mas_sessions WHERE expires_at>extract(epoch FROM now())) AND player_id<>:source AND (recv_flag & :flag)<>0
    """),
        params,
    )


def select_bind(db: Session, params):
    return db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:endpoint, 0))"), params
    )


def update_dme_clients(db: Session, params):
    return db.execute(
        text("""
        UPDATE sce.dme_clients c SET udp_ip=:ip,udp_port=:port
        WHERE world_id=:world AND app_id=:app AND player_id=:slot AND peer_ip=:ip
          AND (udp_ip IS NULL OR (udp_ip=:ip AND udp_port=:port))
          AND NOT EXISTS (SELECT FROM sce.dme_clients d WHERE d.udp_ip=:ip AND d.udp_port=:port
                          AND d.connection_id<>c.connection_id)
        RETURNING 1
    """),
        params,
    )


def select_dme_clients_udp(db: Session, params):
    return db.execute(
        text(
            "SELECT * FROM sce.dme_clients c WHERE udp_ip=:ip AND udp_port=:port AND EXISTS (SELECT FROM sce.mas_sessions s WHERE s.token_hash=c.token_hash AND s.expires_at>extract(epoch FROM now()))"
        ),
        params,
    )


def update_dme_clients_mgcl(db: Session, params):
    return db.execute(
        text("""UPDATE sce.dme_clients SET server_session=false,server_authenticated=false
            WHERE connection_id=:cid"""),
        params,
    )


def update_dme_clients_2(db: Session, params):
    return db.execute(
        text("UPDATE sce.dme_clients SET server_session=true WHERE connection_id=:cid"),
        params,
    )


def update_dme_clients_3(db: Session, params):
    return db.execute(
        text(
            "UPDATE sce.dme_clients SET server_authenticated=true WHERE connection_id=:cid"
        ),
        params,
    )


def delete_dme_clients_close(db: Session, params):
    return db.execute(
        text("DELETE FROM sce.dme_clients WHERE connection_id=:id RETURNING *"), params
    )


def update_dme_clients_handle(db: Session, params):
    return db.execute(
        text("UPDATE sce.dme_clients SET ready=true WHERE connection_id=:id"), params
    )


def update_dme_clients_4(db: Session, params):
    return db.execute(
        text("UPDATE sce.dme_clients SET recv_flag=:flag WHERE connection_id=:id"),
        params,
    )


def select_dme_clients_handle(db: Session, params):
    return db.execute(
        text("SELECT * FROM sce.dme_clients WHERE connection_id=:id FOR UPDATE"), params
    )
