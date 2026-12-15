from sqlalchemy import text
from sqlalchemy.orm import Session


def delete_dnas_sessions(db: Session):
    return db.execute(text("DELETE FROM sce.dnas_sessions WHERE expires_at<=now()"))


def insert_dnas_sessions(db: Session, params):
    return db.execute(
        text("""
        INSERT INTO sce.dnas_sessions(token_hash,region,client_ip,title_id,challenge)
        VALUES (:hash,:region,:ip,:title,:echo)
        ON CONFLICT (token_hash,region,client_ip) DO UPDATE SET
            title_id=excluded.title_id, challenge=excluded.challenge, expires_at=excluded.expires_at
    """),
        params,
    )


def select_dnas_titles(db: Session, params):
    return db.execute(
        text("""
        SELECT title_id,token_prefix,sealed_key FROM sce.dnas_titles
        WHERE title_id=:id AND enabled FOR SHARE
    """),
        params,
    )


def select_dnas_sessions(db: Session, match, params):
    return db.scalar(
        text(f"""
        SELECT s.challenge FROM sce.dnas_sessions s JOIN sce.dnas_titles t USING(title_id)
        WHERE {match} AND region=:region AND client_ip=CAST(:ip AS inet)
            AND expires_at>now() AND t.enabled LIMIT 1
    """),
        params,
    )


def select_dnas_responses(db: Session, params):
    return db.scalar(
        text("""
        SELECT body FROM sce.dnas_responses WHERE region=:region AND endpoint=:endpoint
            AND title_auth_id=:title AND request_kind=:kind
    """),
        params,
    )


def select_dnas_error_response(db: Session):
    return db.scalar(text("SELECT body FROM sce.dnas_error_response"))


def insert_dnas_error_response(db: Session, params):
    return db.execute(
        text("""
        INSERT INTO sce.dnas_error_response VALUES(true,:value)
        ON CONFLICT(singleton) DO UPDATE SET body=excluded.body
    """),
        params,
    )


def insert_dnas_responses(db: Session, params):
    return db.execute(
        text("""
            INSERT INTO sce.dnas_responses VALUES(:region,:endpoint,:title,:kind,:body)
            ON CONFLICT(region,endpoint,title_auth_id,request_kind) DO UPDATE SET body=excluded.body
        """),
        params,
    )


def delete_dnas_sessions_register(db: Session, params):
    return db.execute(text("DELETE FROM sce.dnas_sessions WHERE title_id=:id"), params)


def insert_dnas_titles(db: Session, _FIELDS, params):
    return db.execute(
        text(f"""
        INSERT INTO sce.dnas_titles(title_id,name,key_ref,token_prefix,sealed_key)
        VALUES (:id,:name,:ref,:prefix,:sealed)
        ON CONFLICT (title_id) DO UPDATE SET
            name=excluded.name,key_ref=excluded.key_ref,token_prefix=excluded.token_prefix,
            sealed_key=excluded.sealed_key,enabled=true,created_at=now()
        RETURNING {_FIELDS}
    """),
        params,
    )


def delete_dnas_titles(db: Session, params):
    return db.scalar(
        text("DELETE FROM sce.dnas_titles WHERE title_id=:title RETURNING title_id"),
        params,
    )


def select_dnas_titles_handle(db: Session, _FIELDS):
    return db.execute(text(f"SELECT {_FIELDS} FROM sce.dnas_titles ORDER BY title_id"))
