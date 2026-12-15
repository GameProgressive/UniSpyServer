"""Password verifiers and the optional legacy encryptedLoginInfo envelope."""

import os
import secrets
from base64 import b64decode, b64encode
from functools import lru_cache
from hashlib import pbkdf2_hmac
from pathlib import Path
from threading import BoundedSemaphore
from urllib.parse import quote_from_bytes, unquote_to_bytes

from cryptography.exceptions import UnsupportedAlgorithm
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.serialization import load_pem_private_key

from core.contracts.ea.frames import Frame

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


@lru_cache(maxsize=1)
def _key(path: str | None) -> rsa.RSAPrivateKey:
    if not path:
        return rsa.generate_private_key(public_exponent=65537, key_size=2048)
    key = load_pem_private_key(Path(path).read_bytes(), password=None)
    if not isinstance(key, rsa.RSAPrivateKey):
        raise TypeError("Expected an RSA key")
    return key


def _login_key() -> rsa.RSAPrivateKey:
    return _key(os.getenv("UNISPY_FESL_LOGIN_CRYPTO_PRIVATE_KEY_FILE"))


def read(frame: Frame) -> tuple[str, str] | None:
    if any(k.lower() == "encryptedinfo" for k in frame.fields):
        try:
            data = b64decode(
                unquote_to_bytes(frame.get("encryptedInfo")), validate=True
            )
            plain = _login_key().decrypt(data, padding.PKCS1v15())
            parts = plain.partition(b"\0")[0].decode().lstrip("\\").split("\\")
            fields = {
                k.lower(): v for k, v in zip(parts[::2], parts[1::2], strict=True)
            }
            name, password = (
                fields.get("nuid", fields.get("name", "")),
                fields["password"],
            )
        except (ValueError, OSError, TypeError, KeyError, UnsupportedAlgorithm):
            return None
    else:
        name = frame.get("name", frame.get("nuid", frame.get("email")))
        password = frame.get("password")
    return (name, password) if name and password else None


def encrypt(name: str, password: str) -> str | None:
    if "\\" in name or "\\" in password:
        return None
    plain = f"\\nuid\\{name}\\password\\{password}\0".encode()
    try:
        encrypted = _login_key().public_key().encrypt(plain, padding.PKCS1v15())
        return quote_from_bytes(b64encode(encrypted), safe="")
    except (ValueError, OSError, TypeError, UnsupportedAlgorithm):
        return None
