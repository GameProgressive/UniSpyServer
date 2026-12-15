from sqlalchemy import text
from sqlalchemy.orm import Session


def query_store(db: Session, _COMMIT, params):
    return db.scalar(_COMMIT, params)


def select_crysis2_webdata(db: Session, params):
    return db.execute(
        text("""
        SELECT name, CASE WHEN name IN (:name,:alternative) THEN body END
        FROM ea.crysis2_webdata LIMIT 65
    """),
        params,
    )
