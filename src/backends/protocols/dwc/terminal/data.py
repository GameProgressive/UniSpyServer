from sqlalchemy import text
from sqlalchemy.orm import Session


def insert_pkmn_terminal_gallery(db: Session, params):
    return db.scalar(
        text("""
            INSERT INTO dwc.pkmn_terminal_gallery (kind,pid,category,data)
            VALUES (:kind,:pid,:category,:data) RETURNING serial
        """),
        params,
    )


def select_pkmn_terminal_gallery(db: Session, params):
    return db.execute(
        text("""
        SELECT serial,pid,data FROM dwc.pkmn_terminal_gallery
        WHERE kind=:kind AND category=:category ORDER BY serial DESC LIMIT :limit
    """),
        params,
    )


def insert_pkmn_terminal_videos(db: Session, params):
    return db.execute(
        text("""
        INSERT INTO dwc.pkmn_terminal_videos (id,serial,gen,pid,header,data,signature,metagame,country,region,party)
        VALUES (:key,:serial,:gen,:pid,:header,:data,:signature,:metagame,:country,:region,:party)
    """),
        params,
    )


def select_upload_video(db: Session):
    return db.execute(text("SELECT nextval('dwc.pkmn_video_id')"))


def select_pkmn_terminal_videos(db: Session, params):
    return db.execute(
        text("""
        SELECT serial,pid,header FROM dwc.pkmn_terminal_videos
        WHERE gen=:gen AND metagame=ANY(:formats)
            AND (:ranked OR (
                (:species=65535 OR :species=ANY(party))
                AND (:country=255 OR country=:country) AND (:region=255 OR region=:region)
            ))
        ORDER BY CASE WHEN :popular THEN
            popularity * power(0.5::float8, extract(epoch FROM now()-observed_at)/604800.0)
        END DESC, id DESC LIMIT 30
    """),
        params,
    )


def update_pkmn_terminal_videos(db: Session, params):
    return db.execute(
        text("""
        UPDATE dwc.pkmn_terminal_videos SET views=views+:view, saves=saves+:save,
            popularity=popularity*power(0.5::float8, extract(epoch FROM now()-observed_at)/604800.0)+1,
            observed_at=now()
        WHERE gen=:gen AND serial=:serial RETURNING pid,header,data
    """),
        params,
    )


def delete_pkmn_trainer_scores(db: Session, params):
    return db.execute(
        text("""
        DELETE FROM dwc.pkmn_trainer_scores WHERE period IN
          (SELECT id FROM dwc.pkmn_trainer_periods WHERE ends_at <= now() AND id<>:previous)
    """),
        params,
    )


def insert_pkmn_trainer_scores(db: Session, params):
    return db.execute(
        text("""
        INSERT INTO dwc.pkmn_trainer_scores
          (period,pid,trainer_class,birth_month,species,record_type,score)
        VALUES (:period,:pid,:trainer,:month,:species,:kind,:score)
        ON CONFLICT (period,pid,record_type) DO UPDATE SET
          trainer_class=excluded.trainer_class, birth_month=excluded.birth_month,
          species=excluded.species,score=excluded.score
    """),
        params,
    )


def select_pkmn_trainer_scores(db: Session, params):
    return db.execute(
        text("""
        SELECT period, record_type, team.dimension, team.id, sum(score) AS total
        FROM dwc.pkmn_trainer_scores
        CROSS JOIN LATERAL (VALUES (1,trainer_class),(2,birth_month),(3,species)) AS team(dimension,id)
        WHERE period IN (:current,:previous)
        GROUP BY period,record_type,team.dimension,team.id
    """),
        params,
    )


def select_rankings(db: Session):
    return db.execute(text("SELECT pg_advisory_xact_lock(1735685249, 12)"))


def select_pkmn_trainer_periods(db: Session):
    return db.execute(
        text("""
        SELECT id,record_types, ends_at>now() AS active FROM dwc.pkmn_trainer_periods
        WHERE starts_at<=now() ORDER BY starts_at DESC LIMIT 2
    """)
    )


def select_pkmn_trainer_scores_rankings(db: Session, params):
    return db.execute(
        text("""
        SELECT count(*) FROM dwc.pkmn_trainer_scores WHERE period<>:current OR pid<>:pid
    """),
        params,
    )
