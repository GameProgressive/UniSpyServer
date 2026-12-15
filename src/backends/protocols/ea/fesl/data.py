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
