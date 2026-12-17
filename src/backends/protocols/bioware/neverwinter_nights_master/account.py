"""Compatibility with the original NWN account enrollment and login protocol."""

from core.settings import runtime_options
import hashlib
import hmac
import re
import secrets
import string

from sqlalchemy.orm import Session

from core.contracts.neverwinter_nights_master import Command

from . import data as storage
from .wire import field, word


def _lookup(db: Session, name: str):
    for entry in runtime_options.get("UNISPY_NWMASTER_ACCOUNTS", "").split(","):
        user, _, digest = entry.strip().partition(":")
        if name == user and re.fullmatch("[0-9a-fA-F]{32}", digest):
            storage.insert_biomaster_accounts(
                db, {"name": name, "digest": digest.lower()}
            )
            break
    return storage.select_biomaster_accounts(db, {"name": name}).first()


def _create(db: Session, name: str, email: str, digest: str | None) -> int:
    if digest is None:
        return 1
    existing = _lookup(db, name)
    if existing is None:
        inserted = storage.insert_biomaster_accounts_create(
            db, {"name": name, "digest": digest, "email": email}
        ).scalar()
        if inserted:
            return 0
        # A concurrent BMCC committed first. Only an identical retry succeeds.
        existing = _lookup(db, name)
    return (
        0
        if existing
        and hmac.compare_digest(existing.password_md5_hex, digest)
        and existing.email == email
        else 0x82
    )


def account(db: Session, cmd: Command) -> list[bytes]:
    port, name = cmd.port, cmd.name
    if cmd.tag == "BMMA":
        salt = field(
            "".join(
                secrets.choice(string.ascii_letters + string.digits) for _ in range(8)
            )
        )
        return [b"BMDA" + word(1) + salt + salt]

    if cmd.tag == "BMPA":
        salt, proof = cmd.salt, cmd.proof
        entry = _lookup(db, name)
        result = b"BMPR" + field(name)
        if not entry:
            return [result + word(1)]
        expected = (
            hashlib.md5(entry.password_md5_hex.encode() + salt, usedforsecurity=False)
            .hexdigest()
            .encode()
        )
        if not hmac.compare_digest(expected, proof):
            return [result + word(1)]
        version = runtime_options.get("UNISPY_NWMASTER_GAME_VERSION", "1.69")
        replies = [result + word(0), b"BMRB" + word(port) + field(version)]
        if motd := runtime_options.get("UNISPY_NWMASTER_MOTD", "").strip():
            replies.append(b"BMMB" + field(motd))
        return replies

    if cmd.tag == "BMCC":
        return [b"BMCD" + field(name) + word(_create(db, name, cmd.email, cmd.digest))]
    return [b"BMCB" + field(name) + word(2 if _lookup(db, name) else 0)]
