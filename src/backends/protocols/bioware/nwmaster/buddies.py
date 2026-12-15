"""Persistent buddy lists and independent, expiring availability flags."""

from ipaddress import IPv4Address, ip_address

from sqlalchemy.orm import Session

from . import data as storage
from .registry import reap
from .wire import MAX_PACKET, Reader, field, setting, word


def _list(db: Session, account: str) -> bytes:
    reap(db)
    rows = storage.select_biomaster_buddies(db, {"account": account})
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
    storage.select_update(db, params)
    if not add:
        storage.delete_biomaster_buddies(db, params)
        return b"BMBD" + field(account) + word(0)
    row = storage.select_biomaster_buddies_update(db, params).one()
    if not row.present:
        if row.used + 16 + len(buddy.encode()) > MAX_PACKET:
            return b"BMBB" + field(account) + word(1)
        storage.insert_biomaster_buddies(db, params)
    return b"BMBB" + field(account) + word(0)


def _set_availability(db: Session, account: str, value: int) -> bytes:
    params = {
        "account": account,
        "value": value,
        "max": setting("MAX_AVAILABILITIES", 65536),
        "ttl": setting("AVAILABILITY_TTL_SECS", 300),
    }
    storage.select_set_availability(db)
    storage.delete_biomaster_availability(db)
    changed = storage.insert_biomaster_availability(db, params).scalar()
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
    flag = storage.select_biomaster_availability(db, {"account": account}).scalar()
    return b"BMBJ" + word(0) + word(flag or 0)
