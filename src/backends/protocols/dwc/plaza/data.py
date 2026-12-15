from sqlalchemy import text
from sqlalchemy.orm import Session


def insert_pkmn_plaza_runtime(db: Session, params):
    return db.execute(
        text("""
        INSERT INTO dwc.pkmn_plaza_runtime (schedule,vip,questionnaire)
        VALUES (:schedule,:vip,:questionnaire)
        ON CONFLICT (singleton) DO UPDATE SET
        schedule=excluded.schedule,vip=excluded.vip,questionnaire=excluded.questionnaire
    """),
        params,
    )


def update_pkmn_plaza_runtime(db: Session, params):
    return db.scalar(
        text("""
            UPDATE dwc.pkmn_plaza_runtime
            SET schedule=coalesce(:schedule,schedule), vip=coalesce(:vip,vip),
                questionnaire=coalesce(:questionnaire,questionnaire)
            WHERE singleton RETURNING singleton
        """),
        params,
    )


def insert_pkmn_plaza_profiles(db: Session, params):
    return db.execute(
        text("""
            INSERT INTO dwc.pkmn_plaza_profiles (pid,data) VALUES (:pid,:data)
            ON CONFLICT (pid) DO UPDATE SET data=excluded.data
        """),
        params,
    )


def insert_pkmn_plaza_submissions(db: Session, params):
    return db.execute(
        text("""
            INSERT INTO dwc.pkmn_plaza_submissions (pid,request_context,serial,question,answer,ot,gender,country,region)
            VALUES (:pid,:context,:serial,:question,:answer,:ot,:gender,:country,:region)
        """),
        params,
    )


def select_pkmn_plaza_runtime(db: Session):
    return db.execute(
        text(
            "SELECT schedule,vip,questionnaire FROM dwc.pkmn_plaza_runtime WHERE singleton"
        )
    )
