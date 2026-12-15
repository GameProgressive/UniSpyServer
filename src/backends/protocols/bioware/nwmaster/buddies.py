"""Persistent buddy lists and independent, expiring availability flags."""

from ipaddress import IPv4Address, ip_address

from sqlalchemy import text
from sqlalchemy.orm import Session

from .registry import reap
from .wire import MAX_PACKET, Reader, field, setting, word


def _list(db: Session, account: str) -> bytes:
    reap(db)
    rows = db.execute(
        text("""
        SELECT b.buddy,host(p.ip) AS ip,p.game_port
        FROM bioware.biomaster_buddies b
        LEFT JOIN bioware.biomaster_presence p ON b.buddy=p.account
        WHERE b.account=:account ORDER BY b.buddy
        LIMIT 8188
    """),
        {"account": account},
    )
    entries = bytearray()
    count = 0
    for row in rows:
        addr = ip_address(row.ip) if row.ip else None
        ip = int(addr) if isinstance(addr, IPv4Address) else 0
        entries.extend(
            field(row.buddy) + ip.to_bytes(4, "little") + word(row.game_port or 0)
        )
        if len(entries) + 8 > MAX_PACKET:
            return b"BMBF" + word(1) + word(0)
        count += 1
    return b"BMBF" + word(0) + word(count) + entries


def _update(db: Session, account: str, buddy: str, add: bool) -> bytes:
    params = {"account": account, "buddy": buddy}
    # Lock one list for both the byte-budget check and the mutation.
    db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:account,5121))"), params
    )
    if not add:
        db.execute(
            text(
                "DELETE FROM bioware.biomaster_buddies WHERE account=:account AND buddy=:buddy"
            ),
            params,
        )
        return b"BMBD" + field(account) + word(0)
    row = db.execute(
        text("""
        SELECT COALESCE(sum(octet_length(buddy)+8),0) AS used, bool_or(buddy=:buddy) AS present
        FROM bioware.biomaster_buddies WHERE account=:account
    """),
        params,
    ).one()
    if not row.present:
        if row.used + 16 + len(buddy.encode()) > MAX_PACKET:
            return b"BMBB" + field(account) + word(1)
        db.execute(
            text(
                "INSERT INTO bioware.biomaster_buddies(account,buddy) VALUES (:account,:buddy)"
            ),
            params,
        )
    return b"BMBB" + field(account) + word(0)


def _set_availability(db: Session, account: str, value: int) -> bytes:
    params = {
        "account": account,
        "value": value,
        "max": setting("MAX_AVAILABILITIES", 65536),
        "ttl": setting("AVAILABILITY_TTL_SECS", 300),
    }
    db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended('bioware.availability',0))")
    )
    db.execute(
        text("DELETE FROM bioware.biomaster_availability WHERE expires_at<=now()")
    )
    changed = db.execute(
        text("""
        INSERT INTO bioware.biomaster_availability(account,availability,expires_at)
        SELECT :account,:value,now()+:ttl * interval '1 second'
        WHERE EXISTS(SELECT 1 FROM bioware.biomaster_availability WHERE account=:account)
           OR (SELECT count(*) FROM bioware.biomaster_availability)<:max
        ON CONFLICT (account) DO UPDATE SET availability=excluded.availability, expires_at=excluded.expires_at
        RETURNING account
    """),
        params,
    ).scalar()
    return b"BMBH" + word(int(changed is None))


def buddies(db: Session, tag: bytes, reader: Reader) -> bytes:
    reader.u16()
    account = reader.text()
    if tag in {b"BMBA", b"BMBC"}:
        buddy = reader.text()
        reader.finish()
        return _update(db, account, buddy, tag == b"BMBA")
    if tag == b"BMFG":
        value = reader.u16()
        reader.finish()
        return _set_availability(db, account, value)
    reader.finish()
    if tag == b"BMBE":
        return _list(db, account)
    flag = db.execute(
        text("""
        SELECT availability FROM bioware.biomaster_availability
        WHERE account=:account AND expires_at>now()
    """),
        {"account": account},
    ).scalar()
    return b"BMBJ" + word(0) + word(flag or 0)
