from sqlalchemy import text
from sqlalchemy.orm import Session


def insert_dls1_policies(db: Session, params):
    return db.execute(
        text("""
            INSERT INTO dwc.dls1_policies
                (environment, gamecd, selection_mode, force_single_count, password_hash, enabled)
            VALUES (:env, :code, :mode, :single, :digest, :enabled)
            ON CONFLICT (environment, gamecd) DO UPDATE SET
                selection_mode = excluded.selection_mode,
                force_single_count = excluded.force_single_count,
                password_hash = excluded.password_hash,
                enabled = excluded.enabled
        """),
        params,
    )


def insert_dls1_content(db: Session, params):
    return db.execute(
        text("""
            INSERT INTO dwc.dls1_content
                (environment, gamecd, filename, description, attr1, attr2, attr3, starts_at, ends_at, body)
            VALUES (:env, :code, :name, :description, :a, :b, :c, :start, :end, :body)
            ON CONFLICT (environment, gamecd, filename) DO UPDATE SET
                description = excluded.description, attr1 = excluded.attr1,
                attr2 = excluded.attr2, attr3 = excluded.attr3,
                starts_at = excluded.starts_at, ends_at = excluded.ends_at,
                body = excluded.body
        """),
        params,
    )


def delete_dls1_content(db: Session, params):
    return db.execute(
        text(
            "DELETE FROM dwc.dls1_content WHERE environment = :env AND gamecd = :code AND filename = :name"
        ),
        params,
    )


def select_dls1_policies(db: Session, params):
    return db.execute(
        text("""
            SELECT selection_mode, force_single_count, password_hash, enabled
            FROM dwc.dls1_policies WHERE environment = :env AND gamecd = :code
            FOR SHARE
        """),
        params,
    )


def select_download(db: Session, _AVAILABLE, params):
    return db.scalar(text("SELECT count(*) " + _AVAILABLE), params)


def select_download_download(db: Session, _AVAILABLE, params):
    return db.scalar(
        text("SELECT body " + _AVAILABLE + " AND filename = :name"), params
    )


def query_listing(db: Session, sql, params):
    return db.execute(sql, params)


def query_listing_listing(db: Session, sql, params):
    return db.execute(sql, params)
