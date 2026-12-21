"""Decode and encode the legacy encryptedLoginInfo envelope."""

from base64 import b64decode, b64encode
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote_from_bytes, unquote_to_bytes

from cryptography.exceptions import UnsupportedAlgorithm
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.serialization import load_pem_private_key

from core.settings import runtime_options
from frontends.electronic_arts.library.codec import Frame


@lru_cache(maxsize=1)
def _key(path: str | None) -> rsa.RSAPrivateKey:
    if not path:
        return rsa.generate_private_key(public_exponent=65537, key_size=2048)
    key = load_pem_private_key(Path(path).read_bytes(), password=None)
    if not isinstance(key, rsa.RSAPrivateKey):
        raise TypeError("Expected an RSA key")
    return key


def _login_key() -> rsa.RSAPrivateKey:
    return _key(runtime_options.get("UNISPY_FESL_LOGIN_CRYPTO_PRIVATE_KEY_FILE"))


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
