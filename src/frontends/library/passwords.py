"""Unlock device-wrapped account grants without transferring game passwords."""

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
    response = handler.send(handler.path, handler.fields | {"envelope_lookup": True})
    return handler.result_type.model_validate(response).grant_envelope


def enroll(service: str, raw: bytes) -> tuple[str, str]:
    """Bind an independent account grant to a local password."""
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    material = derive(raw)
    nonce = secrets.token_bytes(12)
    grant = secrets.token_bytes(32)
    sealed = AESGCM(material[16:]).encrypt(nonce, grant, service.encode())
    return grant.hex(), (material[:16] + nonce + sealed).hex()


def unlock(service: str, raw: bytes, envelope: str) -> str:
    """Invalid credentials yield no grant, including corrupt or legacy records."""
    from cryptography.exceptions import InvalidTag
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM

    try:
        data = bytes.fromhex(envelope)
        if len(data) != 76:
            return ""
        key = derive(raw, data[:16].hex())[16:]
        return AESGCM(key).decrypt(data[16:28], data[28:], service.encode()).hex()
    except (ValueError, InvalidTag):
        return ""
