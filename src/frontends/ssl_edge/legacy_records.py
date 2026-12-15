"""SSLv3 and TLS 1.0 key schedule and protected records for legacy consoles."""

import hashlib
import hmac

from cryptography.hazmat.decrepit.ciphers.algorithms import ARC4
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from .legacy_hello import AES128_SHA, AES256_SHA, RC4_MD5, RC4_SHA, SSL3

MAX_PLAIN = 16384
HANDSHAKE = 22
CHANGE_CIPHER = 20
ALERT = 21
APPLICATION = 23


def record(kind: int, version: bytes, body: bytes) -> bytes:
    return bytes([kind]) + version + len(body).to_bytes(2) + body


def message(kind: int, body: bytes) -> bytes:
    return bytes([kind]) + len(body).to_bytes(3) + body


def _p_hash(secret: bytes, seed: bytes, algorithm: str, size: int) -> bytes:
    a, result = seed, bytearray()
    while len(result) < size:
        a = hmac.digest(secret, a, algorithm)
        result.extend(hmac.digest(secret, a + seed, algorithm))
    return bytes(result[:size])


def _derive(
    version: bytes, secret: bytes, label: bytes, seed: bytes, size: int
) -> bytes:
    if version == SSL3:
        result = bytearray()
        for i in range((size + 15) // 16):
            pad = bytes([65 + i]) * (i + 1)
            inner = hashlib.sha1(pad + secret + seed).digest()
            result.extend(hashlib.md5(secret + inner).digest())
        return bytes(result[:size])
    half = (len(secret) + 1) // 2
    md5 = _p_hash(secret[:half], label + seed, "md5", size)
    sha1 = _p_hash(secret[-half:], label + seed, "sha1", size)
    return bytes(a ^ b for a, b in zip(md5, sha1))


def _ssl3_digest(secret: bytes, algorithm: str, prefix: bytes, body: bytes) -> bytes:
    count = 48 if algorithm == "md5" else 40
    inner = hashlib.new(algorithm, prefix + secret + b"\x36" * count + body).digest()
    return hashlib.new(algorithm, secret + b"\x5c" * count + inner).digest()


def finished(
    version: bytes, master: bytes, transcript: bytes, *, server: bool
) -> bytes:
    if version == SSL3:
        sender = b"SRVR" if server else b"CLNT"
        payload = b"".join(
            _ssl3_digest(master, alg, transcript + sender, b"")
            for alg in ("md5", "sha1")
        )
    else:
        digest = hashlib.md5(transcript).digest() + hashlib.sha1(transcript).digest()
        label = b"server finished" if server else b"client finished"
        payload = _derive(version, master, label, digest, 12)
    return message(20, payload)


class RecordCipher:
    """One independent, ordered record stream per direction."""

    def __init__(
        self, version: bytes, mac: bytes, key: bytes, iv: bytes, *, encrypt: bool
    ):
        self.version = version
        self.mac = mac
        self.algorithm = "md5" if len(mac) == 16 else "sha1"
        self.cbc = bool(iv)
        self.sequence = 0
        self.limit = MAX_PLAIN + len(mac) + (256 if self.cbc else 0)
        cipher = (
            Cipher(algorithms.AES(key), modes.CBC(iv))
            if self.cbc
            else Cipher(ARC4(key), None)
        )
        self.context = cipher.encryptor() if encrypt else cipher.decryptor()

    def _mac(self, kind: int, data: bytes) -> bytes:
        if self.sequence >= 1 << 64:
            raise OSError("Record sequence exhausted")
        seq = self.sequence.to_bytes(8)
        if self.version == SSL3:
            return _ssl3_digest(
                self.mac, self.algorithm, b"", seq + record(kind, b"", data)
            )
        return hmac.digest(
            self.mac, seq + record(kind, self.version, data), self.algorithm
        )

    def seal(self, kind: int, data: bytes) -> bytes:
        if len(data) > MAX_PLAIN:
            raise OSError("TLS plaintext too large")
        plain = data + self._mac(kind, data)
        if self.cbc:
            pad = 16 - len(plain) % 16
            plain += bytes([pad - 1]) * pad
        self.sequence += 1
        return record(kind, self.version, self.context.update(plain))

    def open(self, kind: int, ciphertext: bytes) -> bytes:
        if len(ciphertext) > self.limit or (self.cbc and len(ciphertext) % 16):
            raise OSError("Invalid TLS record length")
        plain = self.context.update(ciphertext)
        if self.cbc:
            body = self._check_cbc(kind, plain)
        else:
            size = len(self.mac)
            body = plain[:-size]
            if not hmac.compare_digest(plain[-size:], self._mac(kind, body)):
                raise OSError("Invalid TLS record")
        if len(body) > MAX_PLAIN:
            raise OSError("TLS plaintext too large")
        self.sequence += 1
        return body

    def _check_cbc(self, kind: int, plain: bytes) -> bytes:
        # Check all possible padding lengths, independent of the decrypted
        # padding byte. Do identical MAC work for equal public record sizes.
        maximum = len(plain) - len(self.mac)
        found, length = False, 0
        for pad in range(1, min(256, maximum) + 1):
            candidate = maximum - pad
            tag = self._mac(kind, plain[:candidate]) + bytes([pad - 1]) * pad
            match = hmac.compare_digest(plain[candidate:], tag)
            length |= int(match) * candidate
            found |= match
        if not found:
            raise OSError("Invalid TLS record")
        return plain[:length]


def keys(
    version: bytes,
    suite: int,
    pre_master: bytes,
    client_random: bytes,
    server_random: bytes,
    *,
    server: bool = True,
) -> tuple[bytes, RecordCipher, RecordCipher]:
    """Return master secret and protection states for client and server records."""
    if suite not in (RC4_MD5, RC4_SHA, AES128_SHA, AES256_SHA):
        raise OSError("Unsupported cipher suite")
    mac_len = 16 if suite == RC4_MD5 else 20
    key_len = 32 if suite == AES256_SHA else 16
    iv_len = 16 if suite in (AES128_SHA, AES256_SHA) else 0
    master = _derive(
        version, pre_master, b"master secret", client_random + server_random, 48
    )
    key_start = 2 * mac_len
    iv_start = key_start + 2 * key_len
    block = _derive(
        version,
        master,
        b"key expansion",
        server_random + client_random,
        iv_start + 2 * iv_len,
    )
    client_cipher = RecordCipher(
        version,
        block[:mac_len],
        block[key_start : key_start + key_len],
        block[iv_start : iv_start + iv_len],
        encrypt=not server,
    )
    server_cipher = RecordCipher(
        version,
        block[mac_len:key_start],
        block[key_start + key_len : iv_start],
        block[iv_start + iv_len :],
        encrypt=server,
    )
    return master, client_cipher, server_cipher
