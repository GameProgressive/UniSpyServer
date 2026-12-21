"""FESL password verifiers."""

import secrets
from base64 import b64decode

_ROUNDS = 600_000
_PREFIX = "$fesl$pbkdf2-sha256$v1$" + str(_ROUNDS) + "$"


def salt_hex(stored: str) -> str:
    if not stored.startswith(_PREFIX):
        return ""
    try:
        left, right = stored[len(_PREFIX) :].split("$")
        salt, digest = b64decode(left, validate=True), b64decode(right, validate=True)
    except ValueError:
        return ""
    return salt.hex() if len(salt) == 16 and len(digest) == 32 else ""


def verify(candidate: str, stored: str) -> bool:
    return bool(salt_hex(stored)) and secrets.compare_digest(
        candidate.encode(), stored.rsplit("$", 1)[1].encode()
    )
