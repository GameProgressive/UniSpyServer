from sqlalchemy import text
from sqlalchemy.orm import Session


def insert_mas_accounts(db: Session, params):
    return db.scalar(
        text("""INSERT INTO sce.mas_accounts(username,password,account_type,created_at)
         VALUES(:name,:hash,:kind,:created) ON CONFLICT (username) DO NOTHING RETURNING accountid"""),
        params,
    )


def update_mas_accounts(db: Session, params):
    return db.execute(
        text("UPDATE sce.mas_accounts SET last_login_at=:now WHERE accountid=:id"),
        params,
    )


def delete_mas_sessions(db: Session, params):
    return db.execute(
        text("DELETE FROM sce.mas_sessions WHERE expires_at<=:now"), params
    )


def insert_mas_sessions(db: Session, params):
    return db.execute(
        text("""INSERT INTO sce.mas_sessions(token_hash,accountid,app_id,session_key,expires_at)
                      VALUES(:token,:id,:app,:key,:expiry)"""),
        params,
    )


def query_login(db: Session, lookup, params):
    return db.execute(lookup, params)


def query_login_login(db: Session, lookup, params):
    return db.execute(lookup, params)


def query_login_2(db: Session, lookup, params):
    return db.execute(lookup, params)
