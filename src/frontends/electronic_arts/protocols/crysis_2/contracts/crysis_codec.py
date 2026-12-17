"""Retail webdata envelope. This legacy content checksum is not a trust boundary."""

import hashlib
import hmac
import zlib


def _stream(data: bytes, key: bytes) -> bytes:
    # The public format starts with the identity permutation and no scheduling.
    state = list(range(256))
    j = 0
    if key:
        for index in range(256):
            j = (j + key[index % len(key)] + state[index]) & 255
            state[index], state[j] = state[j], state[index]
    j = 0
    output = bytearray(data)
    for pos in range(-1024, len(output)):
        i = (pos + 1) & 255
        j = (j + state[i]) & 255
        state[i], state[j] = state[j], state[i]
        if pos >= 0:
            output[pos] ^= state[(state[i] + state[j]) & 255]
    return bytes(output)


def protect(
    data: bytes, key: bytes = b"", salt: bytes = b"", *, level: int = -1
) -> bytes:
    compressed = zlib.compress(data, level=level, wbits=-15)
    digest = hashlib.md5(salt + compressed).digest()
    return _stream(compressed + digest, key)


def unprotect(data: bytes, key: bytes, salt: bytes, limit: int) -> bytes:
    if len(data) <= 16 or limit <= 0:
        raise ValueError("Invalid resource size")
    raw = _stream(data, key)
    payload, signature = raw[:-16], raw[-16:]
    if not hmac.compare_digest(signature, hashlib.md5(salt + payload).digest()):
        raise ValueError("Invalid resource signature")
    decoder = zlib.decompressobj(-15)
    try:
        decoded = decoder.decompress(payload, limit + 1)
    except zlib.error as exc:
        raise ValueError("Bad compressed resource") from exc
    if (
        len(decoded) > limit
        or not decoder.eof
        or decoder.unused_data
        or decoder.unconsumed_tail
    ):
        raise ValueError("Bad compressed data length")
    return decoded
