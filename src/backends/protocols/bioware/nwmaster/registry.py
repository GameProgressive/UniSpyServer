"""Game-server registration, public key status, and expiring presence."""

import struct

from sqlalchemy import text
from sqlalchemy.orm import Session

from core.contracts.gateway import Request

from .wire import Reader, field, setting, word


def reap(db: Session):
    # A single mutation boundary protects registration, presence, and removal,
    # including writes from concurrent backend processes.
    db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended('bioware.registry',0))")
    )
    db.execute(
        text("""
        WITH expired AS (
            DELETE FROM bioware.biomaster_servers WHERE expires_at<=now()
            RETURNING ip,port
        )
        DELETE FROM bioware.biomaster_presence p USING expired s
        WHERE p.ip=s.ip AND p.port=s.port
    """)
    )
    db.execute(text("DELETE FROM bioware.biomaster_presence WHERE expires_at<=now()"))


def _register(db: Session, peer: dict, port: int) -> bytes:
    params = {**peer, "game_port": port, "limit": setting("MAX_SERVERS", 16384)}
    accepted = db.execute(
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
    ).scalar()
    if accepted is None:
        return b""
    db.execute(
        text("""
        UPDATE bioware.biomaster_presence SET expires_at=NULL
        WHERE ip=CAST(:ip AS inet) AND port=:port AND expires_at IS NOT NULL
    """),
        peer,
    )
    return b"BMSR" + word(0)


def _validate(db: Session, peer: dict, reader: Reader) -> bytes:
    claimed = reader.u16()
    reader.take(8)  # flags and embedded player address, never a destination
    reader.blob()  # client salt
    keys = []
    for _ in reader.count(4, maximum=64):
        keys.append(reader.text())
        reader.blob()  # supplied proof cannot be checked without original key data
    account = reader.text()
    reader.finish()
    ttl = setting("UNREGISTERED_PRESENCE_TTL_SECS", 300)
    maximum = setting("MAX_PRESENCE", 65536)
    reap(db)
    admitted = db.execute(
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
        {
            **peer,
            "ttl": ttl,
            "claimed": claimed,
            "keys": keys,
            "account": account,
            "maximum": maximum,
        },
    ).scalar()
    if not admitted:
        return b""

    # The registry records public identifiers only. Revalidation never replaces
    # the first owner, expansion, or operator-supplied ban.
    entries = bytearray(b"BMAR" + word(len(keys)))
    for index, key in enumerate(keys):
        expansion = min(index, 3)
        status = db.execute(
            text("""
            INSERT INTO bioware.biomaster_cdkeys(publickey,expansion,first_account)
            VALUES (:key,:expansion,:account)
            ON CONFLICT(publickey) DO UPDATE SET last_seen=now()
            RETURNING status
        """),
            {"key": key, "expansion": expansion, "account": account},
        ).scalar_one()
        entries.extend(
            field(key.encode()[:8].ljust(8, b"\0"))
            + word(int(status == "banned"))
            + word(expansion)
        )
    return bytes(entries)


def registry(db: Session, request: Request, tag: bytes, reader: Reader) -> bytes:
    peer = {
        "ip": request.client_ip,
        "port": request.client_port,
        "ttl": setting("SERVER_TTL_SECS", 300),
    }
    if tag == b"BMAU":
        return _validate(db, peer, reader)
    if tag == b"BMST":
        port = reader.u16()
        reader.finish()
        reap(db)
        return _register(db, peer, port)

    changes: dict[str, object] = {}
    keys = []
    shutdown = False
    if tag == b"BMSU":
        values = struct.unpack("<BBH2xBxB", reader.take(9))
        changes = dict(
            zip(
                ("platform", "gametype", "build", "gamespy", "expansion"),
                values,
                strict=True,
            )
        )
    elif tag == b"BMMO":
        changes = {
            "expansion": reader.take(1)[0],
            "modulename": reader.text(1024, empty=True),
        }
    elif tag == b"BMDC":
        reader.u16()
        players = reader.count(2)
        shutdown = not players
        for _ in players:
            keys.extend(reader.text() for _ in reader.count(2, maximum=64))
    reader.finish()
    reap(db)
    if shutdown:
        db.execute(
            text(
                "DELETE FROM bioware.biomaster_presence WHERE ip=CAST(:ip AS inet) AND port=:port"
            ),
            peer,
        )
        db.execute(
            text(
                "DELETE FROM bioware.biomaster_servers WHERE ip=CAST(:ip AS inet) AND port=:port"
            ),
            peer,
        )
        return b""
    if keys:
        db.execute(
            text("""
            DELETE FROM bioware.biomaster_presence
            WHERE ip=CAST(:ip AS inet) AND port=:port AND public_keys && CAST(:keys AS text[])
        """),
            {**peer, "keys": keys},
        )
    # Names come exclusively from the two literal update layouts above.
    assignments = "".join(f", {name}=:{name}" for name in changes)
    db.execute(
        text(f"""
        UPDATE bioware.biomaster_servers SET expires_at=now()+:ttl * interval '1 second' {assignments}
        WHERE ip=CAST(:ip AS inet) AND port=:port
    """),
        {**peer, **changes},
    )
    return b""
