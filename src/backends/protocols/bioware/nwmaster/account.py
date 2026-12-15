"""Compatibility with the original NWN account enrollment and login protocol."""

import hashlib
import hmac
import math
import os
import re
import secrets
import string
import struct
from pathlib import Path

from Crypto.PublicKey import RSA
from Crypto.Util.number import getPrime
from sqlalchemy import text
from sqlalchemy.orm import Session

from .wire import Reader, field, word


def _creation_key() -> RSA.RsaKey:
    path = os.getenv("UNISPY_NWMASTER_CREATION_KEY_FILE")
    if path:
        key = RSA.import_key(Path(path).read_bytes())
        if key.has_private() and key.size_in_bits() == 512 and key.e == 65537:
            return key
        raise ValueError("Invalid legacy NWMaster creation key")
    # RSA.generate enforces modern sizes. NWN requires exactly 16 limbs.
    exponent = 65537
    while True:
        p, q = getPrime(256), getPrime(256)
        n = p * q
        order = math.lcm(p - 1, q - 1)
        if p != q and n.bit_length() == 512 and math.gcd(order, exponent) == 1:
            return RSA.construct((n, exponent, pow(exponent, -1, order), p, q))


_KEY = _creation_key()


def _swap_words(data: bytes) -> bytes:
    # Most significant 32-bit limb first, each individual limb little-endian.
    return struct.pack("<16I", *struct.unpack(">16I", data))


def _proof(data: bytes) -> str | None:
    if len(data) != 64:
        return None
    cipher = int.from_bytes(_swap_words(data), "big")
    if cipher >= _KEY.n:
        return None
    # The wire format has its own padding. Use PyCryptodome's blinded raw
    # private operation, as used internally by its RSA padding implementations.
    message = _KEY._decrypt_to_bytes(cipher)  # pyright: ignore[reportAttributeAccessIssue]
    limbs = struct.unpack(">16I", message)
    if limbs[0] or limbs[1] & ~0x7FFF != 0x08000000:
        return None
    if any(v > 0x7FFF for v in limbs[2:5] + limbs[13:]):
        return None
    if any(v > 0xFFFF for v in limbs[5:13]):
        return None
    return "".join(f"{v:04x}" for v in limbs[5:13])


def _lookup(db: Session, name: str):
    for entry in os.getenv("UNISPY_NWMASTER_ACCOUNTS", "").split(","):
        user, _, digest = entry.strip().partition(":")
        if name == user and re.fullmatch("[0-9a-fA-F]{32}", digest):
            db.execute(
                text("""
                INSERT INTO bioware.biomaster_accounts(name,password_md5_hex)
                VALUES (:name,:digest) ON CONFLICT DO NOTHING
            """),
                {"name": name, "digest": digest.lower()},
            )
            break
    return db.execute(
        text(
            "SELECT password_md5_hex,email FROM bioware.biomaster_accounts WHERE name=:name"
        ),
        {"name": name},
    ).first()


def _create(db: Session, name: str, reader: Reader) -> int:
    if reader.pos == len(reader.data):
        return 1
    email = reader.text(1024, empty=True)
    if reader.pos == len(reader.data):
        return 1
    proof = reader.blob()
    while reader.pos < len(reader.data):
        reader.blob()  # optional client salt and extra product fields
    digest = _proof(proof)
    if digest is None:
        return 1
    existing = _lookup(db, name)
    if existing is None:
        inserted = db.execute(
            text("""
            INSERT INTO bioware.biomaster_accounts(name,password_md5_hex,email)
            VALUES (:name,:digest,:email) ON CONFLICT DO NOTHING RETURNING name
            """),
            {"name": name, "digest": digest, "email": email},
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


def account(db: Session, tag: bytes, reader: Reader) -> list[bytes]:
    port = reader.u16()
    if tag == b"BMMA":
        if reader.pos < len(reader.data):
            reader.u16()
        reader.finish()
        salt = field(
            "".join(
                secrets.choice(string.ascii_letters + string.digits) for _ in range(8)
            )
        )
        return [b"BMDA" + word(1) + salt + salt]

    if tag == b"BMPA":
        salt = reader.blob()
        name = reader.text()
        proof = reader.blob()
        reader.take(4)  # language, platform, client type
        reader.finish()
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
        version = os.getenv("UNISPY_NWMASTER_GAME_VERSION", "1.69")
        replies = [result + word(0), b"BMRB" + word(port) + field(version)]
        if motd := os.getenv("UNISPY_NWMASTER_MOTD", "").strip():
            replies.append(b"BMMB" + field(motd))
        return replies

    name = reader.text()
    if tag == b"BMCC":
        return [b"BMCD" + field(name) + word(_create(db, name, reader))]
    reader.finish()
    result = b"BMCB" + field(name)
    if _lookup(db, name):
        return [result + word(2)]
    public = _KEY.e.to_bytes(4, "little") + _swap_words(_KEY.n.to_bytes(64, "big"))
    return [result + word(0) + field(public)]
