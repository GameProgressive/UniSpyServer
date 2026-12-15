from sqlalchemy import text
from sqlalchemy.orm import Session


def delete_pkmn_gamesync_sessions(db: Session):
    return db.execute(
        text("DELETE FROM dwc.pkmn_gamesync_sessions WHERE expires_at <= now()")
    )


def insert_pkmn_gamesync_sessions(db: Session, params):
    return db.execute(
        text("""
        INSERT INTO dwc.pkmn_gamesync_sessions (owner_id, token_digest, expires_at)
        VALUES (:owner, :digest, now() + :ttl * interval '1 second')
    """),
        params,
    )


def select_pkmn_gamesync_sessions(db: Session, params):
    return db.scalar(
        text("""
        SELECT owner_id FROM dwc.pkmn_gamesync_sessions
        WHERE token_digest=:digest AND expires_at > now()
    """),
        params,
    )


def update_pkmn_gamesync_players(db: Session, params):
    return db.execute(
        text("""
        UPDATE dwc.pkmn_gamesync_players SET status=1, updated_at=now(), uploaded_save=:body,
          dream_world=:dream, rom_code=coalesce(:rom,rom_code), language_code=coalesce(:lang,language_code)
        WHERE gsid=:gsid AND owner_id=:owner
    """),
        params,
    )


def insert_pkmn_gamesync_players(db: Session, params):
    return db.scalar(
        text("""
            INSERT INTO dwc.pkmn_gamesync_players
              (gsid, owner_id, rom_code, language_code, dream_world, status, uploaded_save)
            VALUES (:gsid,:owner,:rom,:lang,:dream,:status,:body)
            ON CONFLICT DO NOTHING RETURNING gsid
        """),
        params,
    )


def update_pkmn_gamesync_players_handle(db: Session, params):
    return db.execute(
        text("""
            UPDATE dwc.pkmn_gamesync_players SET status=0, updated_at=now(),
              download_payload=CASE WHEN :clear THEN NULL ELSE download_payload END
            WHERE gsid=:gsid AND owner_id=:owner
        """),
        params,
    )


def select_pkmn_gamesync_players(db: Session, params):
    return db.execute(
        text("""
        SELECT * FROM dwc.pkmn_gamesync_players
        WHERE gsid=:gsid AND owner_id=:owner FOR UPDATE
    """),
        params,
    )
