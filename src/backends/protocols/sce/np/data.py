from sqlalchemy import text
from sqlalchemy.orm import Session


def insert_np_accounts(db: Session, params):
    return db.scalar(
        text("""
        INSERT INTO sce.np_accounts(npid,online_name,avatar_url,email,email_check,password_salt,password_hash)
        VALUES (:name,:online,:avatar,:email,:canonical,:salt,:digest)
        ON CONFLICT DO NOTHING RETURNING user_id
    """),
        params,
    )


def select_np_accounts(db: Session, params):
    return db.scalar(
        text("SELECT 1 FROM sce.np_accounts WHERE lower(npid)=lower(:name)"), params
    )


def delete_np_sessions(db: Session):
    return db.execute(text("DELETE FROM sce.np_sessions WHERE expires_at<=now()"))


def insert_np_sessions(db: Session, params):
    return db.scalar(
        text("""
        INSERT INTO sce.np_sessions(user_id,connection_id,client_ip)
        VALUES (:uid,:connection,:ip) ON CONFLICT DO NOTHING RETURNING user_id
    """),
        params,
    )


def update_np_accounts(db: Session, params):
    return db.execute(
        text("UPDATE sce.np_accounts SET last_login_at=now() WHERE user_id=:uid"),
        params,
    )


def select_np_accounts_login(db: Session, params):
    return db.execute(
        text("SELECT * FROM sce.np_accounts WHERE lower(npid)=lower(:name)"), params
    )


def insert_np_worlds(db: Session, params):
    return db.execute(
        text(
            "INSERT INTO sce.np_worlds VALUES (:id,:srv,:world) ON CONFLICT DO NOTHING"
        ),
        params,
    )


def insert_np_worlds_discover(db: Session, params):
    return db.execute(
        text("INSERT INTO sce.np_worlds VALUES (:id,:srv,1) ON CONFLICT DO NOTHING"),
        params,
    )


def select_np_worlds(db: Session, params):
    return db.scalars(
        text(
            "SELECT DISTINCT server_id FROM sce.np_worlds WHERE com_id=:id ORDER BY server_id LIMIT 32760"
        ),
        params,
    )


def select_np_worlds_discover(db: Session, params):
    return db.scalars(
        text(
            "SELECT world_id FROM sce.np_worlds WHERE com_id=:id AND server_id=:srv ORDER BY world_id LIMIT 16380"
        ),
        params,
    )


def update_np_sessions(db: Session, params):
    return db.scalar(
        text("""
        UPDATE sce.np_sessions SET udp_port=:port
        WHERE user_id=:uid AND expires_at>now() AND client_ip=CAST(:ip AS inet)
        RETURNING user_id
    """),
        params,
    )


def select_command(db: Session):
    return db.scalar(text("SELECT nextval('sce.np_ticket_serial')"))


def update_np_sessions_command(db: Session, params):
    return db.execute(
        text("""
        UPDATE sce.np_sessions s SET expires_at=now()+interval '6 minutes'
        FROM sce.np_accounts a WHERE s.connection_id=:cid
            AND a.user_id=s.user_id AND s.expires_at>now() RETURNING s.user_id,a.npid
    """),
        params,
    )


def select_np_sessions(db: Session, params):
    return db.execute(
        text("""
            SELECT host(s.client_ip) AS addr,s.udp_port
            FROM sce.np_sessions s JOIN sce.np_accounts a USING(user_id)
            WHERE lower(a.npid)=lower(:name) AND s.expires_at>now()
              AND NOT EXISTS(SELECT FROM sce.np_relationships r WHERE blocked
                AND (sender,recipient) IN ((:uid,s.user_id),(s.user_id,:uid)))
        """),
        params,
    )


def update_np_sessions_handle(db: Session, params):
    return db.execute(
        text(
            "UPDATE sce.np_sessions SET expires_at=now()+interval '6 minutes' WHERE connection_id=:cid AND expires_at>now()"
        ),
        params,
    )


def select_np_relationships(db: Session, params):
    return db.execute(
        text("""
        SELECT a.npid,s.connection_id,mine.blocked AS outgoing,theirs.blocked AS incoming
        FROM (SELECT recipient AS id FROM sce.np_relationships WHERE sender=:uid
              UNION SELECT sender FROM sce.np_relationships WHERE recipient=:uid) contacts
        JOIN sce.np_accounts a ON a.user_id=contacts.id
        LEFT JOIN sce.np_relationships mine ON (mine.sender,mine.recipient)=(:uid,contacts.id)
        LEFT JOIN sce.np_relationships theirs ON (theirs.sender,theirs.recipient)=(contacts.id,:uid)
        LEFT JOIN sce.np_sessions s ON s.user_id=contacts.id AND s.expires_at>now()
        ORDER BY contacts.id
    """),
        params,
    )


def delete_np_sessions_logout(db: Session, params):
    return db.execute(
        text("""
        DELETE FROM sce.np_sessions s USING sce.np_accounts a
        WHERE a.user_id=s.user_id AND s.connection_id=:cid RETURNING s.user_id,a.npid
    """),
        params,
    )


def select_np_accounts_fits(db: Session, params):
    return db.execute(
        text("""
        SELECT count(*) AS total,
            coalesce(sum(octet_length(a.npid)+2),0)+(
               SELECT octet_length(online_name)+octet_length(avatar_url)+27
               FROM sce.np_accounts WHERE user_id=:uid
            ) AS used
        FROM sce.np_accounts a JOIN (
            SELECT sender AS id FROM sce.np_relationships WHERE recipient=:uid
            UNION SELECT recipient FROM sce.np_relationships WHERE sender=:uid
            UNION SELECT CAST(:peer AS bigint)
        ) contacts ON contacts.id=a.user_id
    """),
        params,
    )


def delete_np_relationships(db: Session, params):
    return db.execute(
        text(
            "DELETE FROM sce.np_relationships WHERE sender=:uid AND recipient=:peer AND blocked"
        ),
        params,
    )


def insert_np_relationships(db: Session, params):
    return db.execute(
        text("INSERT INTO sce.np_relationships VALUES (:uid,:peer,false)"), params
    )


def select_np_accounts_change(db: Session, params):
    return db.execute(
        text("""
        SELECT a.user_id,a.npid,s.connection_id FROM sce.np_accounts a
        LEFT JOIN sce.np_sessions s ON s.user_id=a.user_id AND s.expires_at>now()
        WHERE a.user_id=:uid OR lower(a.npid)=lower(:name)
        ORDER BY a.user_id FOR UPDATE OF a
    """),
        params,
    )


def select_np_relationships_change(db: Session, params):
    return db.execute(
        text("""
        SELECT sender,blocked FROM sce.np_relationships
        WHERE (sender,recipient) IN ((:uid,:peer),(:peer,:uid))
    """),
        params,
    )


def insert_np_relationships_change(db: Session, params):
    return db.execute(
        text(
            "INSERT INTO sce.np_relationships VALUES (:uid,:peer,true) ON CONFLICT DO NOTHING"
        ),
        params,
    )


def delete_np_relationships_change(db: Session, params):
    return db.execute(
        text("""
            DELETE FROM sce.np_relationships WHERE (sender,recipient) IN ((:uid,:peer),(:peer,:uid)) AND NOT blocked
            RETURNING sender
        """),
        params,
    )
