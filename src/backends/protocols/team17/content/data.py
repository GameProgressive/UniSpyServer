from sqlalchemy import text
from sqlalchemy.orm import Session


def insert_titles(db: Session, title_conflict, params):
    return db.execute(
        text(
            """
                INSERT INTO team17.titles(title_key, display_name, enabled)
                VALUES (:title_key, :display_name, :enabled)
                ON CONFLICT (title_key) DO """
            + title_conflict
        ),
        params,
    )


def insert_content_resources(db: Session, resource_conflict, params):
    return db.execute(
        text(
            """
                INSERT INTO team17.content_resources
                    (title_key,host,path,content_type,body,cache_control,enabled)
                VALUES (:title_key,:host,:path,:content_type,:body,:cache_control,:enabled)
                ON CONFLICT (host,path) DO """
            + resource_conflict
        ),
        params,
    )


def select_content_resources(db: Session, params):
    return db.execute(
        text("""
        SELECT CASE WHEN :head THEN NULL ELSE r.body END AS body,
               octet_length(r.body) AS length, r.content_type, r.cache_control
        FROM team17.content_resources r
        JOIN team17.titles t USING(title_key)
        WHERE r.host=:host AND r.path=:path AND r.enabled AND t.enabled
    """),
        params,
    )
