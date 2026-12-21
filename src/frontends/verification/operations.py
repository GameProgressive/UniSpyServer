"""Operator-side frontend computations. No sockets, database or game sessions."""

import hashlib
import hmac
import re
import secrets
from base64 import b64encode
from uuid import UUID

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


def buddy_signatures(rows: list[list]) -> list[str]:
    return [
        hashlib.md5(
            f"gp-request:{sender}:{receiver}:{ident}:{timestamp}".encode(),
            usedforsecurity=False,
        ).hexdigest()
        for sender, receiver, ident, timestamp in rows
    ]


def buddy_verify(row: list, signature: str) -> bool:
    return hmac.compare_digest(signature.encode(), buddy_signatures([row])[0].encode())


def cdkey(key: str, key_hash: str, challenge: str, response: str, reauth: bool) -> bool:
    if not re.match(r"[a-fA-F0-9]{72}", response) or response[:32].lower() != key_hash:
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
    connection: int, session: str, challenge: str | None, players: list[list[str]]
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


def nwn(stored: str, salt_hex: str, proof_hex: str) -> bool:
    expected = hashlib.md5(
        stored.encode() + bytes.fromhex(salt_hex), usedforsecurity=False
    ).hexdigest()
    return hmac.compare_digest(expected.encode(), bytes.fromhex(proof_hex))


def fesl(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600_000)
    return (
        "$fesl$pbkdf2-sha256$v1$600000$"
        + b64encode(salt).decode()
        + "$"
        + b64encode(digest).decode()
    )


def medius(password: str, salt_hex: str) -> str:
    salt = bytes.fromhex(salt_hex)
    if len(salt) != 16:
        raise ValueError
    return (
        salt + hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600_000)
    ).hex()


def web_auth(fields: dict, proof: str, paths: dict):
    from .certificate import verify

    return verify(fields, proof, paths)


def atlas(data: str, identifier: str) -> str:
    from core.contracts.web_services.altas.report import report_model
    from .atlas import validate_snapshot

    return report_model.dump_json(
        validate_snapshot(bytes.fromhex(data), UUID(identifier))
    ).decode()


def atlas_match(data: str, digest: str) -> bool:
    return hmac.compare_digest(hashlib.sha256(bytes.fromhex(data)).hexdigest(), digest)


OPERATIONS = {
    fn.__name__: fn
    for fn in (
        gp_login,
        buddy_signatures,
        buddy_verify,
        cdkey,
        statistics,
        nwn,
        fesl,
        medius,
        web_auth,
        atlas,
        atlas_match,
    )
}
