from sqlalchemy import text
from sqlalchemy.orm import Session


def select_wc24_download_content(db: Session, params):
    return db.execute(
        text("""
        SELECT body,content_type,etag,updated_at FROM dwc.wc24_download_content
        WHERE content_key=:key
    """),
        params,
    )


def select_wc24_accounts(db: Session, params):
    return db.scalars(
        text(
            "SELECT mlid FROM dwc.wc24_accounts WHERE NOT disabled AND mlid>:cursor ORDER BY mlid LIMIT :limit"
        ),
        params,
    )


def select_wc24_download_tasks(db: Session, params):
    return db.scalars(
        text("""
            SELECT settings FROM dwc.wc24_download_tasks
            WHERE (:disabled OR (settings->>'enabled')::boolean)
              AND (:owner='' OR owner_mlid=:owner)
              AND (:app='' OR settings->>'app_id'=:app)
            ORDER BY (settings->>'priority')::int, task_id
        """),
        params,
    )


def insert_wc24_download_content(db: Session, params):
    return db.execute(
        text("""
            INSERT INTO dwc.wc24_download_content AS current(content_key,body,etag,content_type)
            VALUES (:key,:body,:etag,:ctype)
            ON CONFLICT (content_key) DO UPDATE SET
                body=excluded.body,etag=excluded.etag,content_type=excluded.content_type,updated_at=now()
            WHERE current.etag<>excluded.etag OR current.content_type<>excluded.content_type
        """),
        params,
    )


def delete_wc24_download_content(db: Session, params):
    return db.execute(
        text("DELETE FROM dwc.wc24_download_content WHERE content_key=:key"), params
    )


def insert_wc24_download_tasks(db: Session, params):
    return db.execute(
        text("""
            INSERT INTO dwc.wc24_download_tasks(task_id,owner_mlid,content_key,settings)
            VALUES (:id,:owner,:key,CAST(:settings AS jsonb)) ON CONFLICT (task_id)
            DO UPDATE SET owner_mlid=excluded.owner_mlid,content_key=excluded.content_key,settings=excluded.settings
        """),
        params,
    )


def delete_wc24_download_tasks(db: Session, params):
    return db.execute(
        text("DELETE FROM dwc.wc24_download_tasks WHERE task_id=:id"), params
    )


def select_wc24_download_content_operator(db: Session, params):
    return db.scalar(
        text(
            "SELECT content_key FROM dwc.wc24_download_content WHERE content_key=:key FOR KEY SHARE"
        ),
        params,
    )


def select_wc24_accounts_operator(db: Session, params):
    return db.scalar(
        text("SELECT mlid FROM dwc.wc24_accounts WHERE mlid=:id FOR KEY SHARE"), params
    )


def select_wc24_accounts_2(db: Session, params):
    return db.scalar(
        text("SELECT mlid FROM dwc.wc24_accounts WHERE mlid=:id AND NOT disabled"),
        params,
    )
