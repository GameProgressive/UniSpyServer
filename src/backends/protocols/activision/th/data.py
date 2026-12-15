from sqlalchemy import text
from sqlalchemy.orm import Session


def delete_th_upload_rate(db: Session):
    return db.execute(
        text("""
        DELETE FROM activision.th_upload_rate
        WHERE started_at <= clock_timestamp() - interval '60 seconds'
    """)
    )


def insert_th_uploads(db: Session, params):
    return db.execute(
        text("""
        INSERT INTO activision.th_uploads(root,filename,upload,body)
        VALUES (:root,:name,CAST(:metadata AS jsonb),:body)
    """),
        params,
    )


def insert_th_upload_rate(db: Session, params):
    return db.scalar(
        text("""
        INSERT INTO activision.th_upload_rate AS r(client_ip) VALUES (:ip)
        ON CONFLICT (client_ip) DO UPDATE SET attempts=r.attempts+1
        WHERE r.attempts < :limit RETURNING attempts
    """),
        params,
    )


def select_th_publication_settings(db: Session):
    return db.execute(
        text("""
        SELECT upload_quota_files,upload_quota_bytes,uploads_per_minute
        FROM activision.th_publication_settings WHERE singleton FOR UPDATE
    """)
    )


def select_th_uploads(db: Session):
    return db.execute(
        text("""
        SELECT count(*), coalesce(sum(octet_length(body)),0) FROM activision.th_uploads
    """)
    )


def select_th_vaults(db: Session):
    return db.execute(text("SELECT filetype,root FROM activision.th_vaults"))


def select_th_uploads_listing(db: Session, params):
    return db.execute(
        text("""
        SELECT filename,upload,octet_length(body) AS size
        FROM activision.th_uploads
        WHERE root=:root AND published=:published AND upload->>'filetype'=:type
        ORDER BY created_at DESC,filename LIMIT 1024
    """),
        params,
    )


def select_th_uploads_vault(db: Session, params):
    return db.scalar(
        text("""
        SELECT body FROM activision.th_uploads
        WHERE root=:root AND filename=:name AND upload->>'filetype'=:type
        AND (published OR :review)
    """),
        params,
    )


def select_th_reviewers(db: Session, params):
    return db.execute(
        text("""
        SELECT filetype, EXISTS (
            SELECT FROM activision.th_reviewers WHERE client_ip=:ip
        ) AS reviewer FROM activision.th_vaults WHERE root=:root
    """),
        params,
    )


def select_th_assets(db: Session, params):
    return db.execute(
        text("""
        SELECT body,thug2_plain FROM activision.th_assets WHERE host=:host AND path=:path
    """),
        params,
    ).one_or_none()


def update_th_publication_settings(db: Session, params):
    return db.execute(
        text("""
            UPDATE activision.th_publication_settings SET
                upload_quota_bytes=:upload_quota_bytes,
                upload_quota_files=:upload_quota_files,
                uploads_per_minute=:uploads_per_minute WHERE singleton
        """),
        params,
    )


def delete_th_vaults(db: Session):
    return db.execute(text("DELETE FROM activision.th_vaults"))


def delete_th_assets(db: Session):
    return db.execute(text("DELETE FROM activision.th_assets"))


def insert_th_vaults(db: Session, params):
    return db.execute(
        text("""
                INSERT INTO activision.th_vaults(root,filetype) VALUES (:root,:filetype)
            """),
        params,
    )


def insert_th_assets(db: Session, params):
    return db.execute(
        text("""
                INSERT INTO activision.th_assets(host,path,body,thug2_plain) VALUES (:host,:path,:body,:plain)
            """),
        params,
    )
