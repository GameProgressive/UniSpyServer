from sqlalchemy import text
from sqlalchemy.orm import Session


def select_fesl_title_data(db: Session, params):
    return db.execute(
        text("SELECT * FROM ea.fesl_title_data WHERE domain=:domain"), params
    )


def insert_fesl_sessions(db: Session, params):
    return db.scalar(
        text("""
        INSERT INTO ea.fesl_sessions AS s (connection_id,expires_at)
        VALUES (:cid,now()+:timeout*interval '1 second')
        ON CONFLICT (connection_id) DO UPDATE SET expires_at=excluded.expires_at
        WHERE s.expires_at>now() RETURNING sequence
    """),
        params,
    )


def update_fesl_sessions(db: Session, params):
    return db.execute(
        text("UPDATE ea.fesl_sessions SET sequence=:seq WHERE connection_id=:cid"),
        params,
    )


def delete_fesl_sessions(db: Session, params):
    return db.execute(
        text("DELETE FROM ea.fesl_sessions WHERE connection_id=:cid"), params
    )


def select_fesl_sessions(db: Session, params):
    return db.scalar(
        text(
            "SELECT 1 FROM ea.fesl_sessions WHERE connection_id=:cid AND expires_at>now()"
        ),
        params,
    )


def delete_fesl_sessions_dispatch(db: Session):
    return db.execute(
        text("""
            DELETE FROM ea.fesl_sessions WHERE connection_id IN (SELECT connection_id
            FROM ea.fesl_sessions WHERE expires_at<=now() LIMIT 256 FOR UPDATE SKIP LOCKED)
        """)
    )


def delete_fesl_sessions_2(db: Session, params):
    return db.execute(
        text("DELETE FROM ea.fesl_sessions WHERE connection_id=:cid"), params
    )


def update_fesl_sessions_login(db: Session, params):
    return db.execute(
        text("""
        UPDATE ea.fesl_sessions SET user_id=:uid,profile_id=:pid,lkey=:lkey WHERE connection_id=:cid
    """),
        params,
    )


def select_fesl_personas(db: Session, params):
    return db.execute(
        text("""
        SELECT a.*, (SELECT profile_id FROM ea.fesl_personas WHERE user_id=a.user_id
                     ORDER BY profile_id LIMIT 1) AS profile_id
        FROM ea.fesl_accounts a WHERE enabled AND
        (lower(login)=lower(:login) OR lower(email)=lower(:login)) LIMIT 2
    """),
        params,
    )


def select_fesl_game_features(db: Session, params):
    return db.execute(
        text("""
        SELECT * FROM ea.fesl_game_features WHERE user_id=:uid ORDER BY game_feature_id
    """),
        params,
    )


def select_preauth(db: Session):
    return db.execute(text("SELECT pg_advisory_xact_lock(646513982104)"))


def delete_partner_tokens(db: Session, params):
    return db.execute(
        text("""
        DELETE FROM common.partner_tokens WHERE token_hash IN
        (SELECT token_hash FROM ea.fesl_grants WHERE expires_at<=:now ORDER BY expires_at LIMIT 128)
        AND expires_at<=:now
    """),
        params,
    )


def insert_fesl_grants(db: Session, params):
    return db.execute(
        text("""
        INSERT INTO ea.fesl_grants (token_hash,user_id,profile_id,expires_at)
        SELECT token_hash,:uid,:pid,expires_at FROM common.partner_tokens WHERE token_hash=:digest
    """),
        params,
    )


def select_fesl_grants(db: Session, params):
    return db.execute(
        text("""
        SELECT count(*),count(*) FILTER (WHERE g.user_id=:uid AND g.profile_id=:pid)
        FROM ea.fesl_grants g JOIN common.partner_tokens t USING (token_hash)
        WHERE t.expires_at>:now AND NOT t.revoked
    """),
        params,
    )


def select_fesl_entitlements(db: Session, params):
    return db.execute(
        text("""
        SELECT * FROM ea.fesl_entitlements WHERE user_id=:uid ORDER BY entitlement_id
    """),
        params,
    )


def select_fesl_personas_reply(db: Session, params):
    return db.scalar(
        text("""
            SELECT profile_id FROM ea.fesl_personas WHERE user_id=:uid AND lower(name)=lower(:name)
        """),
        params,
    )


def update_fesl_sessions_reply(db: Session, params):
    return db.execute(
        text("UPDATE ea.fesl_sessions SET profile_id=:pid WHERE connection_id=:cid"),
        params,
    )


def select_fesl_personas_2(db: Session, params):
    return db.scalars(
        text(
            "SELECT name FROM ea.fesl_personas WHERE user_id=:uid ORDER BY profile_id"
        ),
        params,
    )


def select_fesl_sessions_reply(db: Session, params):
    return db.execute(
        text("""
        SELECT a.*,s.profile_id,s.lkey,p.name AS persona FROM ea.fesl_sessions s
        JOIN ea.fesl_accounts a USING (user_id)
        LEFT JOIN ea.fesl_personas p USING (user_id,profile_id)
        WHERE connection_id=:cid AND a.enabled
    """),
        params,
    )
