"""Compatibility with the original NWN account enrollment and login protocol."""

from core.settings import runtime_options
from backends.services.account_grants import owns

from sqlalchemy.orm import Session

from core.contracts.neverwinter_nights_master import Command

from . import data as storage
from .wire import field, word


def configured(name: str) -> tuple[str, str] | None:
    for entry in runtime_options.get("UNISPY_NWMASTER_ACCOUNTS", "").split(","):
        username, _, value = entry.strip().partition(":")
        if username == name:
            grant, _, envelope = value.partition(":")
            if not grant or not envelope:
                raise ValueError("Expected a device-prepared NWMaster account")
            return grant, envelope
    return None


def _lookup(db: Session, name: str):
    if prepared := configured(name):
        storage.insert_biomaster_accounts(
            db, {"name": name, "digest": prepared[0], "envelope": prepared[1]}
        )
    return storage.select_biomaster_accounts(db, {"name": name}).first()


def _create(
    db: Session, name: str, email: str, digest: str | None, envelope: str
) -> int:
    if digest is None:
        return 1
    existing = _lookup(db, name)
    if existing is None:
        if not envelope:
            return 1
        inserted = storage.insert_biomaster_accounts_create(
            db, {"name": name, "digest": digest, "envelope": envelope, "email": email}
        ).scalar()
        if inserted:
            return 0
        # A concurrent BMCC committed first. Only an identical retry succeeds.
        existing = _lookup(db, name)
    return (
        0
        if existing and owns(digest, existing.account_grant) and existing.email == email
        else 0x82
    )


def account(db: Session, cmd: Command) -> list[bytes]:
    port, name = cmd.port, cmd.name
    if cmd.tag == "BMPA":
        entry = _lookup(db, name)
        result = b"BMPR" + field(name)
        if not entry:
            return [result + word(1)]
        if not cmd.digest or not owns(cmd.digest, entry.account_grant):
            return [result + word(1)]
        version = runtime_options.get("UNISPY_NWMASTER_GAME_VERSION", "1.69")
        replies = [result + word(0), b"BMRB" + word(port) + field(version)]
        if motd := runtime_options.get("UNISPY_NWMASTER_MOTD", "").strip():
            replies.append(b"BMMB" + field(motd))
        return replies

    if cmd.tag == "BMCC":
        return [
            b"BMCD"
            + field(name)
            + word(_create(db, name, cmd.email, cmd.digest, cmd.grant_envelope))
        ]
    return [b"BMCB" + field(name) + word(2 if _lookup(db, name) else 0)]
