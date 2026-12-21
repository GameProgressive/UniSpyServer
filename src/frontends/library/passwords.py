"""Derive local account verifiers without transferring console passwords."""

import hashlib
import secrets
from threading import BoundedSemaphore

_workers = BoundedSemaphore(4)


def derive(raw: bytes, salt_hex: str = "", *, rounds: int = 600_000) -> bytes:
    salt = bytes.fromhex(salt_hex) if salt_hex else secrets.token_bytes(16)
    if len(salt) != 16:
        raise ValueError("Invalid password salt")
    with _workers:
        return salt + hashlib.pbkdf2_hmac("sha256", raw, salt, rounds)


def lookup(handler) -> str:
    # The caller removes the password first. Do not retry the final mutation.
    response = handler.send(handler.path, handler.fields | {"salt_lookup": True})
    return handler.result_type.model_validate(response).password_salt
