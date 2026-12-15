from sqlalchemy import text
from sqlalchemy.orm import Session


def select_mkw_active(db: Session, params):
    return db.execute(
        text("""
        SELECT a.course_id,a.event_id,a.active_from,a.active_until,l.details,c.rkc_payload,
               tracks.payload AS tracks,ghosts.payload AS ghosts
        FROM dwc.mkw_active a JOIN dwc.mkw_localizations l USING (game_id,competition_id,region,language)
        JOIN dwc.mkw_competitions c USING (game_id,competition_id)
        LEFT JOIN dwc.mkw_downloads tracks ON tracks.game_id=a.game_id AND tracks.file_name=:tracks
        LEFT JOIN dwc.mkw_downloads ghosts ON ghosts.game_id=a.game_id AND ghosts.file_name=:ghosts
        WHERE a.game_id=:game AND a.region=:region AND a.language=:language
    """),
        params,
    )


def select_mkw_downloads(db: Session, params):
    return db.execute(
        text("""
            SELECT payload,content_type,updated_at FROM dwc.mkw_downloads
            WHERE game_id=:game AND file_name=:name
        """),
        params,
    )


def delete_mkw_downloads(db: Session, params):
    return db.execute(
        text("DELETE FROM dwc.mkw_downloads WHERE game_id=:game AND file_name=:name"),
        params,
    )


def insert_mkw_downloads(db: Session, params):
    return db.execute(
        text("""
            INSERT INTO dwc.mkw_downloads(game_id,file_name,payload,content_type)
            VALUES (:game,:name,:payload,:type) ON CONFLICT (game_id,file_name)
            DO UPDATE SET payload=excluded.payload,content_type=excluded.content_type,updated_at=now()
        """),
        params,
    )


def select_activate(db: Session, params):
    return db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:locale,0))"), params
    )


def insert_mkw_active(db: Session, params):
    return db.execute(
        text("""
        INSERT INTO dwc.mkw_active(game_id,competition_id,region,language,course_id,event_id,active_from,active_until)
        VALUES (:game,:id,:region,:language,:course,:event,:start,:end)
        ON CONFLICT (game_id,region,language) DO UPDATE SET competition_id=excluded.competition_id,
            course_id=excluded.course_id,event_id=excluded.event_id,active_from=excluded.active_from,
            active_until=excluded.active_until
    """),
        params,
    )


def select_mkw_localizations(db: Session, params):
    return db.scalar(
        text("""
            SELECT competition_id FROM dwc.mkw_localizations
            WHERE game_id=:game AND region=:region AND language=:language
            ORDER BY (competition_id<=:anchor),competition_id LIMIT 1
        """),
        params,
    )


def select_mkw_localizations_activate(db: Session, params):
    return db.execute(
        text("""
        SELECT l.details,c.rkc_payload,c.rkc_source,c.max_time_ms FROM dwc.mkw_localizations l
        JOIN dwc.mkw_competitions c USING (game_id,competition_id)
        WHERE game_id=:game AND competition_id=:id AND region=:region AND language=:language
        FOR SHARE OF l,c
    """),
        params,
    )


def select_mkw_active_activate(db: Session, params):
    return db.scalar(
        text("""
                SELECT competition_id FROM dwc.mkw_active WHERE game_id=:game AND region=:region AND language=:language
            """),
        params,
    )


def insert_mkw_regions(db: Session, params):
    return db.execute(
        text("""
            INSERT INTO dwc.mkw_regions(game_id,region_id,region_name) VALUES (:game,:region,:name)
            ON CONFLICT (game_id,region_id) DO UPDATE SET region_name=excluded.region_name
        """),
        params,
    )


def insert_mkw_contests(db: Session, params):
    return db.execute(
        text("""
            INSERT INTO dwc.mkw_contests(game_id,region_id,course_id,contest_message,special_message,ghosts)
            VALUES (:game,:region,:course,:contest,:special,CAST(:ghosts AS jsonb))
            ON CONFLICT (game_id,region_id,course_id) DO UPDATE SET contest_message=excluded.contest_message,
                special_message=excluded.special_message,ghosts=excluded.ghosts
        """),
        params,
    )


def insert_mkw_competitions(db: Session, params):
    return db.execute(
        text("""
            INSERT INTO dwc.mkw_competitions(game_id,competition_id,rkc_payload,rkc_source,max_time_ms)
            VALUES (:game,:id,:payload,:source,:limit) ON CONFLICT (game_id,competition_id)
            DO UPDATE SET rkc_payload=excluded.rkc_payload,rkc_source=excluded.rkc_source,max_time_ms=excluded.max_time_ms
        """),
        params,
    )


def insert_mkw_localizations(db: Session, params):
    return db.scalar(
        text("""
            INSERT INTO dwc.mkw_localizations(game_id,competition_id,region,language,details)
            SELECT game_id,competition_id,:region,:language,CAST(:details AS jsonb)
            FROM dwc.mkw_competitions WHERE game_id=:game AND competition_id=:id
            ON CONFLICT (game_id,competition_id,region,language) DO UPDATE SET details=excluded.details
            RETURNING competition_id
        """),
        params,
    )
