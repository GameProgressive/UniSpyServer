from sqlalchemy import text
from sqlalchemy.orm import Session


def insert_wapp_assets(db: Session, params):
    return db.execute(
        text("""
            INSERT INTO dwc.wapp_assets (path, content_type, etag, last_modified, body)
            VALUES (:path, :mime, :etag, :modified, :body)
            ON CONFLICT (path) DO UPDATE SET
                content_type = excluded.content_type, etag = excluded.etag,
                last_modified = excluded.last_modified, body = excluded.body,
                updated_at = now()
        """),
        params,
    )


def select_wapp_assets(db: Session, params):
    return db.scalar(
        text("SELECT body FROM dwc.wapp_assets WHERE path = :path"), params
    )


def select_wapp_assets_handle(db: Session, params):
    return db.execute(
        text("""
            SELECT content_type, etag, last_modified, octet_length(body) AS size
            FROM dwc.wapp_assets WHERE path = :path FOR SHARE
        """),
        params,
    )
