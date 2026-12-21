"""Frontend protocol functions. No sockets, database or game sessions."""

import hashlib
import hmac
import re
from base64 import b64encode
from frontends.library.passwords import derive

from core.contracts.presence_connection_manager.enums import LoginType
from .login import generate_proof


def gp_login(
    user: str,
    kind: int,
    partner: int,
    client: str,
    server: str,
    response: str,
    credential: str,
) -> str | None:
    if not client or not server or not response.isascii():
        return None
    mode = LoginType(kind)
    if mode == LoginType.AUTH_TOKEN:
        credential = hashlib.md5(credential.encode(), usedforsecurity=False).hexdigest()
    expected = generate_proof(user, mode, partner, client, server, credential)
    if not hmac.compare_digest(expected, response.lower()):
        return None
    return generate_proof(user, mode, partner, server, client, credential)


def buddy_signatures(rows: list[tuple[int, int, int, str]]) -> list[str]:
    return [
        hashlib.md5(
            f"gp-request:{sender}:{receiver}:{ident}:{timestamp}".encode(),
            usedforsecurity=False,
        ).hexdigest()
        for sender, receiver, ident, timestamp in rows
    ]


def buddy_verify(row: tuple[int, int, int, str], signature: str) -> bool:
    return hmac.compare_digest(signature.encode(), buddy_signatures([row])[0].encode())


def product_hash(response: str) -> str:
    return response[:32].lower() if re.match(r"[a-fA-F0-9]{72}", response) else ""


def cdkey(key: str, key_hash: str, challenge: str, response: str, reauth: bool) -> bool:
    if not key_hash or product_hash(response) != key_hash:
        return False
    nonce = int(response[32:40], 16) % 0xFFFF
    message = f"{challenge}{nonce}{key}" if reauth else f"{key}{nonce}{challenge}"
    expected = hashlib.md5(message.encode(), usedforsecurity=False).hexdigest()
    return hmac.compare_digest(expected, response[40:72].lower())


def player_proof(value: int, secret: str) -> str:
    challenge = bytes(
        ord(ch) + 17 + i for i, ch in enumerate(f"{value & 0xFFFFFFFF:08x}")
    )
    return hashlib.md5(secret.encode() + challenge, usedforsecurity=False).hexdigest()


def statistics(
    connection: int,
    session: str,
    challenge: str | None,
    players: list[tuple[str | None, str]],
) -> bool:
    value = (connection or int(session)) ^ 0x38F371E6
    if connection == 0:
        if not isinstance(challenge, str) or int(challenge) != value:
            return False
    elif challenge is not None:
        return False
    return bool(players) and all(
        secret
        and proof.isascii()
        and hmac.compare_digest(player_proof(value, secret), proof.lower())
        for secret, proof in players
    )


def nwn(stored: str, salt: bytes, proof: bytes) -> bool:
    expected = hashlib.md5(stored.encode() + salt, usedforsecurity=False).hexdigest()
    return hmac.compare_digest(expected.encode(), proof)


def fesl(password: str) -> str:
    candidate = derive(password.encode())
    salt, digest = candidate[:16], candidate[16:]
    return (
        "$fesl$pbkdf2-sha256$v1$600000$"
        + b64encode(salt).decode()
        + "$"
        + b64encode(digest).decode()
    )


def medius(password: str, salt_hex: str) -> str:
    if not salt_hex:
        raise ValueError("Missing Medius salt")
    return derive(password.encode(), salt_hex).hex()


def atlas_match(data: bytes, digest: str) -> bool:
    return hmac.compare_digest(hashlib.sha256(data).hexdigest(), digest)
