from sqlalchemy import text
from sqlalchemy.orm import Session


def delete_svo_sessions(db: Session):
    return db.execute(text("DELETE FROM sce.svo_sessions WHERE expires_at<=now()"))


def insert_svo_accounts(db: Session, params):
    return db.execute(
        text("""
        INSERT INTO sce.svo_accounts (app_id, name) VALUES (:app_id, :name)
        ON CONFLICT (app_id,name) DO UPDATE SET name=excluded.name
        RETURNING account_id
    """),
        params,
    )


def insert_svo_sessions(db: Session, params):
    return db.execute(
        text("""
        INSERT INTO sce.svo_sessions(key_hash,account_id) VALUES (:digest,:account)
        RETURNING floor(extract(epoch FROM created_at))::bigint
    """),
        params,
    )


def delete_svo_sessions_handle(db: Session, params):
    return db.execute(text("DELETE FROM sce.svo_sessions WHERE key_hash=:hash"), params)
