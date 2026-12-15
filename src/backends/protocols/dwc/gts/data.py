from sqlalchemy import text
from sqlalchemy.orm import Session


def insert_gts_profiles(db: Session, params):
    return db.execute(
        text("""
        INSERT INTO dwc.gts_profiles AS p (generation,pid,body,updated_at)
        VALUES (:g,:pid,:body,:now)
        ON CONFLICT (generation,pid) DO UPDATE SET
            body=COALESCE(excluded.body,p.body),updated_at=:now
    """),
        params,
    )
