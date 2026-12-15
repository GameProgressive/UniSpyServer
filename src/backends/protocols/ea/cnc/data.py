from sqlalchemy import text
from sqlalchemy.orm import Session


def insert_cnc_ladder_reports(db: Session, params):
    return db.execute(
        text("""
            INSERT INTO ea.cnc_ladder_reports(gamename, source_ip, body)
            VALUES (:game, CAST(:ip AS inet), :body)
        """),
        params,
    )


def select_cnc_content(db: Session, params):
    return db.execute(
        text("SELECT body, last_modified FROM ea.cnc_content WHERE path=:path"), params
    )
