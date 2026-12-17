"""FESL password verifiers."""

import secrets
from base64 import b64decode, b64encode
from hashlib import pbkdf2_hmac
from threading import BoundedSemaphore

_ROUNDS = 600_000
_PREFIX = "$fesl$pbkdf2-sha256$v1$" + str(_ROUNDS) + "$"
_WORKERS = BoundedSemaphore(4)


def verifier(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = pbkdf2_hmac("sha256", password.encode(), salt, _ROUNDS)
    return _PREFIX + b64encode(salt).decode() + "$" + b64encode(digest).decode()


def verify(password: str, stored: str) -> bool:
    if not stored.startswith(_PREFIX):
        return False
    try:
        left, right = stored[len(_PREFIX) :].split("$")
        salt, digest = b64decode(left, validate=True), b64decode(right, validate=True)
    except ValueError:
        return False
    if len(salt) != 16 or len(digest) != 32 or not _WORKERS.acquire(blocking=False):
        return False
    try:
        actual = pbkdf2_hmac("sha256", password.encode(), salt, _ROUNDS)
        return secrets.compare_digest(digest, actual)
    finally:
        _WORKERS.release()
