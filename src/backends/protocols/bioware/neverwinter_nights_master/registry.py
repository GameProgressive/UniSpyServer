"""Game-server registration, public key status, and expiring presence."""

from sqlalchemy.orm import Session

from core.contracts.bioware.neverwinter_nights_master_requests import NWMasterRequest
from core.contracts.neverwinter_nights_master import Command

from . import data as storage
from .wire import field, setting, word


def reap(db: Session):
    # A single mutation boundary protects registration, presence, and removal,
    # including writes from concurrent backend processes.
    storage.select_reap(db)
    storage.with_biomaster_servers(db)
    storage.delete_biomaster_presence(db)


def _register(db: Session, peer: dict, port: int) -> bytes:
    params = {**peer, "game_port": port, "limit": setting("MAX_SERVERS", 16384)}
    accepted = storage.insert_biomaster_servers(db, params).scalar()
    if accepted is None:
        return b""
    storage.update_biomaster_presence(db, peer)
    return b"BMSR" + word(0)


def _validate(db: Session, peer: dict, cmd: Command) -> bytes:
    claimed, keys, account = cmd.port, cmd.keys, cmd.name
    ttl = setting("UNREGISTERED_PRESENCE_TTL_SECS", 300)
    maximum = setting("MAX_PRESENCE", 65536)
    reap(db)
    admitted = storage.insert_biomaster_presence(
        db,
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
        status = storage.insert_biomaster_cdkeys(
            db, {"key": key, "expansion": expansion, "account": account}
        ).scalar_one()
        entries.extend(
            field(key.encode()[:8].ljust(8, b"\0"))
            + word(int(status == "banned"))
            + word(expansion)
        )
    return bytes(entries)


def registry(db: Session, request: NWMasterRequest) -> bytes:
    peer = {
        "ip": request.client_ip,
        "port": request.client_port,
        "ttl": setting("SERVER_TTL_SECS", 300),
    }
    if request.tag == "BMAU":
        return _validate(db, peer, request)
    reap(db)
    if request.tag == "BMST":
        return _register(db, peer, request.port)
    changes = request.changes if request.tag in ("BMSU", "BMMO") else {}
    shutdown = request.tag == "BMDC" and request.shutdown
    keys = request.keys if request.tag == "BMDC" else []
    if shutdown:
        storage.delete_biomaster_presence_registry(db, peer)
        storage.delete_biomaster_servers(db, peer)
        return b""
    if keys:
        storage.delete_biomaster_presence_2(db, {**peer, "keys": keys})
    # Names come exclusively from the two literal update layouts above.
    storage.update_biomaster_servers(db, changes, peer)
    return b""
