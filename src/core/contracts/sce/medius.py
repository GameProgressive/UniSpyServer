"""SCE-RT wire formats for Medius. These legacy ciphers are for game compatibility only."""

import hashlib
import hmac
import math
import secrets
import struct

_MASK = 0xFFFFFFFF
MAX_PAYLOAD = 8192


def frame(id: int, payload: bytes, checksum: bytes = b"") -> bytes:
    if not 0 <= id <= 127 or len(payload) > MAX_PAYLOAD or len(checksum) not in (0, 4):
        raise ValueError("Invalid SCE-RT frame")
    return (
        struct.pack("<BH", id | (0x80 if checksum else 0), len(payload))
        + checksum
        + payload
    )


def parse(packet: bytes) -> tuple[int, bytes, bytes]:
    if len(packet) < 3:
        raise ValueError("Incomplete SCE-RT frame")
    tag, length = struct.unpack_from("<BH", packet)
    offset = 7 if tag & 0x80 else 3
    if length > MAX_PAYLOAD or len(packet) != offset + length:
        raise ValueError("Incorrect SCE-RT length")
    return tag & 127, packet[offset:], packet[3:offset]


def cstr(data: bytes) -> str:
    return data.partition(b"\0")[0].decode("utf-8", errors="replace")


def fixed(text: str, width: int) -> bytes:
    if width < 1:
        raise ValueError("Invalid field width")
    data = text.partition("\0")[0].encode()[: width - 1]
    return data.ljust(width, b"\0")


def connect(data: bytes) -> tuple[int, int, int, str, str]:
    """Parse v1.08 or v1.10 ClientConnectTcp and its optional trailing keys."""
    if len(data) in (73, 90, 107):
        base, major, minor = 73, data[0], data[1]
    elif len(data) in (72, 89, 106):
        base, major, minor = 72, 1, 10
    else:
        raise ValueError("Incorrect Medius connect length")
    app_id = struct.unpack_from("<I", data, base - 68)[0]
    return major, minor, app_id, cstr(data[base : base + 17]), cstr(data[base + 17 :])


def _rc4(key: bytes, digest: bytes, data: bytes, decrypt: bool) -> bytes:
    # The console variant uses two key schedules and feeds back plaintext.
    state = list(range(255, -1, -1))
    for source, step in ((digest, 5), (key, 3)):
        j = 0
        for i in range(256):
            index = i * step & 255
            j = (state[index] + source[i % len(source)] + j) & 255
            state[index], state[j] = state[j], state[index]
    out = bytearray(len(data))
    x = y = 0
    for i, value in enumerate(data):
        x = (x + 5) & 255
        y = (y + state[x]) & 255
        state[x], state[y] = state[y], state[x]
        out[i] = value ^ state[(state[x] + state[y]) & 255]
        y = (y + state[out[i] if decrypt else value]) & 255
    return bytes(out)


def _rotate(value: int, shift: int) -> int:
    value &= _MASK
    return ((value << shift) | (value >> (32 - shift))) & _MASK


def _rcq_pass(state: list[int], data: bytes, decrypt: bool = False) -> bytes:
    result = bytearray()
    a, b, c, d = state
    for (word,) in struct.iter_unpack("<I", data + bytes(-len(data) % 4)):
        d ^= 0x5B3AA654
        c = _rotate(c + a + d, 7)
        b = _rotate(b + d + c, 11)
        c ^= 0x75970A4D
        a = _rotate(a + c + b, 17)
        d = (d + ((a & b) | (c & ~b))) & _MASK
        a ^= _MASK
        b ^= _MASK
        value = word ^ d
        d = word if decrypt else value
        result.extend(struct.pack("<I", value))
    state[:] = [a, b, c, d]
    return bytes(result[: len(data)])


def _rcq(key: bytes, digest: bytes, data: bytes, decrypt: bool) -> bytes:
    state = list(struct.unpack_from("<4I", key))
    _rcq_pass(state, digest)
    _rcq_pass(state, struct.pack("<4I", *state))
    return _rcq_pass(state, data, decrypt)


def _digest(data: bytes, context: int, ps3: bool = False) -> bytes:
    if ps3:
        state = [0, 0, 0, 0]
        _rcq_pass(state, bytes(16))
        _rcq_pass(state, data)
        result = sum(state)
    else:
        result = int.from_bytes(hashlib.sha1(data).digest()[:4], "little")
    return ((result & 0x1FFFFFFF) | (context << 29)).to_bytes(4, "little")


def seal(
    key: bytes, payload: bytes, context: int = 3, ps3: bool = False
) -> tuple[bytes, bytes]:
    if len(key) != 64:
        raise ValueError("Invalid session key")
    digest = _digest(payload, context, ps3)
    return (_rcq if ps3 else _rc4)(key, digest, payload, False), digest


def unseal(
    key: bytes, payload: bytes, checksum: bytes, context: int = 3, ps3: bool = False
) -> bytes:
    if len(key) != 64 or len(checksum) != 4:
        raise ValueError("Missing key or integrity checksum")
    data = (_rcq if ps3 else _rc4)(key, checksum, payload, True)
    if not hmac.compare_digest(checksum, _digest(data, context, ps3)):
        raise ValueError("Invalid integrity checksum")
    return data


checksum = _digest


def rsa_encrypt(modulus: int, payload: bytes, ps3: bool = False) -> tuple[bytes, bytes]:
    if len(payload) != 64 or not 508 <= modulus.bit_length() <= 512 or not modulus & 1:
        raise ValueError("Invalid Medius RSA key")
    value = pow(int.from_bytes(payload, "little"), 17, modulus)
    return value.to_bytes(64, "little"), _digest(payload, 7, ps3)


def rsa_decrypt(
    n: int, d: int, payload: bytes, checksum: bytes, ps3: bool = False
) -> bytes:
    if (
        len(payload) != 64
        or len(checksum) != 4
        or not 508 <= n.bit_length() <= 512
        or not n & 1
        or not 1 < d < n
    ):
        raise ValueError("Invalid Medius RSA envelope")
    # Blind the legacy operation using a fresh random factor.
    factor = secrets.randbelow(n - 2) + 2
    while math.gcd(factor, n) != 1:
        factor = secrets.randbelow(n - 2) + 2
    cipher = int.from_bytes(payload, "little") % n
    message = pow(cipher * pow(factor, 17, n) % n, d, n) * pow(factor, -1, n) % n
    if pow(message, 17, n) != cipher:
        raise ValueError("Invalid Medius RSA envelope")
    # A little-endian 512-bit client modulus can exceed the server modulus.
    for value in (message, message + n):
        if value.bit_length() <= 512:
            raw = value.to_bytes(64, "little")
            if hmac.compare_digest(checksum, _digest(raw, 7, ps3)):
                return raw
    raise ValueError("Invalid Medius RSA envelope")
