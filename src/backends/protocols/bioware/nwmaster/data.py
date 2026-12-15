from sqlalchemy import text
from sqlalchemy.orm import Session


def select_biomaster_buddies(db: Session, params):
    return db.execute(
        text("""
        SELECT b.buddy,host(p.ip) AS ip,p.game_port
        FROM bioware.biomaster_buddies b
        LEFT JOIN bioware.biomaster_presence p ON b.buddy=p.account
        WHERE b.account=:account ORDER BY b.buddy
        LIMIT 8188
    """),
        params,
    )


def select_update(db: Session, params):
    return db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:account,5121))"), params
    )


def delete_biomaster_buddies(db: Session, params):
    return db.execute(
        text(
            "DELETE FROM bioware.biomaster_buddies WHERE account=:account AND buddy=:buddy"
        ),
        params,
    )


def insert_biomaster_buddies(db: Session, params):
    return db.execute(
        text(
            "INSERT INTO bioware.biomaster_buddies(account,buddy) VALUES (:account,:buddy)"
        ),
        params,
    )


def select_biomaster_buddies_update(db: Session, params):
    return db.execute(
        text("""
        SELECT COALESCE(sum(octet_length(buddy)+8),0) AS used, bool_or(buddy=:buddy) AS present
        FROM bioware.biomaster_buddies WHERE account=:account
    """),
        params,
    )


def select_set_availability(db: Session):
    return db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended('bioware.availability',0))")
    )


def delete_biomaster_availability(db: Session):
    return db.execute(
        text("DELETE FROM bioware.biomaster_availability WHERE expires_at<=now()")
    )


def insert_biomaster_availability(db: Session, params):
    return db.execute(
        text("""
        INSERT INTO bioware.biomaster_availability(account,availability,expires_at)
        SELECT :account,:value,now()+:ttl * interval '1 second'
        WHERE EXISTS(SELECT 1 FROM bioware.biomaster_availability WHERE account=:account)
           OR (SELECT count(*) FROM bioware.biomaster_availability)<:max
        ON CONFLICT (account) DO UPDATE SET availability=excluded.availability, expires_at=excluded.expires_at
        RETURNING account
    """),
        params,
    )


def select_biomaster_availability(db: Session, params):
    return db.execute(
        text("""
        SELECT availability FROM bioware.biomaster_availability
        WHERE account=:account AND expires_at>now()
    """),
        params,
    )


def select_reap(db: Session):
    return db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended('bioware.registry',0))")
    )


def with_biomaster_servers(db: Session):
    return db.execute(
        text("""
        WITH expired AS (
            DELETE FROM bioware.biomaster_servers WHERE expires_at<=now()
            RETURNING ip,port
        )
        DELETE FROM bioware.biomaster_presence p USING expired s
        WHERE p.ip=s.ip AND p.port=s.port
    """)
    )


def delete_biomaster_presence(db: Session):
    return db.execute(
        text("DELETE FROM bioware.biomaster_presence WHERE expires_at<=now()")
    )


def update_biomaster_presence(db: Session, params):
    return db.execute(
        text("""
        UPDATE bioware.biomaster_presence SET expires_at=NULL
        WHERE ip=CAST(:ip AS inet) AND port=:port AND expires_at IS NOT NULL
    """),
        params,
    )


def insert_biomaster_servers(db: Session, params):
    return db.execute(
        text("""
        INSERT INTO bioware.biomaster_servers(ip,port,lport,expires_at)
        SELECT CAST(:ip AS inet),:port,:game_port,now()+:ttl * interval '1 second'
        WHERE EXISTS(SELECT 1 FROM bioware.biomaster_servers WHERE ip=CAST(:ip AS inet) AND port=:port)
            OR (SELECT count(*) FROM bioware.biomaster_servers)<:limit
        ON CONFLICT(ip,port) DO UPDATE
        SET lport=excluded.lport,expires_at=excluded.expires_at,
            platform=0,gametype=0,build=0,gamespy=0,expansion=0,modulename=NULL
        RETURNING port
    """),
        params,
    )


def insert_biomaster_presence(db: Session, params):
    return db.execute(
        text("""
        INSERT INTO bioware.biomaster_presence(account,ip,port,game_port,public_keys,expires_at)
        SELECT :account,CAST(:ip AS inet),:port,COALESCE(s.lport,:claimed),CAST(:keys AS text[]),
               CASE WHEN s.ip IS NULL THEN now()+:ttl * interval '1 second' END
        FROM (SELECT 1) x LEFT JOIN bioware.biomaster_servers s
             ON s.ip=CAST(:ip AS inet) AND s.port=:port
        WHERE EXISTS(SELECT 1 FROM bioware.biomaster_presence WHERE account=:account)
           OR (SELECT count(*) FROM bioware.biomaster_presence)<:maximum
        ON CONFLICT(account) DO UPDATE SET ip=excluded.ip,port=excluded.port,
            game_port=excluded.game_port,public_keys=excluded.public_keys,expires_at=excluded.expires_at
        RETURNING account
    """),
        params,
    )


def insert_biomaster_cdkeys(db: Session, params):
    return db.execute(
        text("""
            INSERT INTO bioware.biomaster_cdkeys(publickey,expansion,first_account)
            VALUES (:key,:expansion,:account)
            ON CONFLICT(publickey) DO UPDATE SET last_seen=now()
            RETURNING status
        """),
        params,
    )


def update_biomaster_servers(db: Session, assignments, params):
    return db.execute(
        text(f"""
        UPDATE bioware.biomaster_servers SET expires_at=now()+:ttl * interval '1 second' {assignments}
        WHERE ip=CAST(:ip AS inet) AND port=:port
    """),
        params,
    )


def delete_biomaster_presence_registry(db: Session, params):
    return db.execute(
        text(
            "DELETE FROM bioware.biomaster_presence WHERE ip=CAST(:ip AS inet) AND port=:port"
        ),
        params,
    )


def delete_biomaster_servers(db: Session, params):
    return db.execute(
        text(
            "DELETE FROM bioware.biomaster_servers WHERE ip=CAST(:ip AS inet) AND port=:port"
        ),
        params,
    )


def delete_biomaster_presence_2(db: Session, params):
    return db.execute(
        text("""
            DELETE FROM bioware.biomaster_presence
            WHERE ip=CAST(:ip AS inet) AND port=:port AND public_keys && CAST(:keys AS text[])
        """),
        params,
    )


def insert_biomaster_accounts(db: Session, params):
    return db.execute(
        text("""
                INSERT INTO bioware.biomaster_accounts(name,password_md5_hex)
                VALUES (:name,:digest) ON CONFLICT DO NOTHING
            """),
        params,
    )


def select_biomaster_accounts(db: Session, params):
    return db.execute(
        text(
            "SELECT password_md5_hex,email FROM bioware.biomaster_accounts WHERE name=:name"
        ),
        params,
    )


def insert_biomaster_accounts_create(db: Session, params):
    return db.execute(
        text("""
            INSERT INTO bioware.biomaster_accounts(name,password_md5_hex,email)
            VALUES (:name,:digest,:email) ON CONFLICT DO NOTHING RETURNING name
            """),
        params,
    )
