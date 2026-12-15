"""Operator key loading, title key derivation and sealed explicit keys."""

import json
import os
import secrets
from functools import lru_cache
from hashlib import sha256
from pathlib import Path

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from core.contracts.sce.dnas import Material


def _read(name: str) -> bytes:
    path = os.getenv("UNISPY_SCE_DNAS_" + name + "_FILE")
    if not path:
        raise ValueError("Missing operator configuration")
    with Path(path).open("rb") as source:
        data = source.read(65537)
    if not 1 <= len(data) <= 65536:
        raise ValueError("Invalid operator configuration")
    return data


def material(*, generated: bool = False, short: bool = False) -> Material:
    data = json.loads(_read("MATERIAL"))
    if not isinstance(data, dict):
        raise TypeError("Invalid operator configuration")

    def field(name: str, size: int, required: bool = True) -> bytes:
        if not required:
            return b""
        value = data.get(name)
        if not isinstance(value, str) or len(value) != 2 * size:
            raise ValueError("Missing DNAS field")
        decoded = bytes.fromhex(value)
        if len(decoded) != size:
            raise ValueError("Invalid DNAS field")
        return decoded

    return Material(
        field("envelope_key", 24, not short),
        field("envelope_iv", 8, not short),
        field("session_key", 8, generated),
        field("session_block", 32, generated),
        field("short_tail", 32, short),
    )


def _prime_test(n: int) -> bool:
    """Replicate the deterministic Miller-Rabin rounds in the server registry."""
    if any(n % p == 0 for p in (2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37)):
        return False
    d = n - 1
    r = 0
    while d % 2 == 0:
        d //= 2
        r += 1
    for i in range(40):
        digest = sha256(b"mr" + n.to_bytes(130) + i.to_bytes(2)).digest()
        x = pow(2 + int.from_bytes(digest) % (n - 3), d, n)
        if x in (1, n - 1):
            continue
        for _ in range(r - 1):
            x = (x * x) % n
            if x == n - 1:
                break
        else:
            return False
    return True


def _prime(label: bytes) -> int:
    stream = b"".join(sha256(label + i.to_bytes(4)).digest() for i in (0, 1))
    n = int.from_bytes(stream) | (3 << 510) | 1
    while not _prime_test(n):
        n += 2
    return n


@lru_cache(maxsize=64)
def _derive(seed: bytes, title_id: str) -> rsa.RSAPrivateKey:
    label = seed + title_id.encode()
    p, q = _prime(label + b"/p"), _prime(label + b"/q")
    e = 65537
    d = pow(e, -1, (p - 1) * (q - 1))
    numbers = rsa.RSAPrivateNumbers(
        p,
        q,
        d,
        rsa.rsa_crt_dmp1(d, p),
        rsa.rsa_crt_dmq1(d, q),
        rsa.rsa_crt_iqmp(p, q),
        rsa.RSAPublicNumbers(e, p * q),
    )
    return numbers.private_key()


def _load(pem: bytes) -> rsa.RSAPrivateKey:
    key = serialization.load_pem_private_key(pem, password=None)
    if not isinstance(key, rsa.RSAPrivateKey) or key.key_size != 1024:
        raise ValueError("Expected a 1024-bit RSA key")
    return key


def _cipher(seed: bytes) -> AESGCM:
    if len(seed) < 32:
        raise ValueError("Key wrapping requires a strong master seed")
    return AESGCM(
        HKDF(
            algorithm=hashes.SHA256(),
            length=32,
            salt=None,
            info=b"unispy/sce/dnas/registry/v1",
        ).derive(seed)
    )


def seal(title_id: str, pem: bytes) -> bytes:
    _load(pem)
    nonce = secrets.token_bytes(12)
    return nonce + _cipher(_read("MASTER_SEED")).encrypt(nonce, pem, title_id.encode())


def resolve(title_id: str, sealed: bytes | None) -> rsa.RSAPrivateKey:
    seed = _read("MASTER_SEED")
    if sealed is None:
        return _derive(seed, title_id)
    return _load(_cipher(seed).decrypt(sealed[:12], sealed[12:], title_id.encode()))
