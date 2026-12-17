"""Decode the SDK's two unchunked, four-byte aligned DIME records."""

from struct import Struct

from core.contracts.web_services.altas.report import MAX_REPORT

_HEADER = Struct(">BBHHHI")


def decode(message: bytes) -> tuple[str, bytes]:
    offset = 0
    parts = []
    for flags, kind, name, media, limit in (
        (12, 32, b"cid:id0", b"http://schemas.xmlsoap.org/soap/envelope/", 65536),
        (10, 16, b"report", b"application/bin", MAX_REPORT),
    ):
        if offset + _HEADER.size > len(message):
            raise ValueError("Missing DIME record")
        f, k, options, identity, mime, size = _HEADER.unpack_from(message, offset)
        if (f, k) != (flags, kind) or not 0 < size <= limit:
            raise ValueError("Invalid DIME header")
        offset += _HEADER.size
        fields = []
        for length in (options, identity, mime, size):
            fields.append(message[offset : offset + length])
            offset += (length + 3) & ~3
            if offset > len(message):
                raise ValueError("Truncated DIME record")
        if fields[1:3] != [name, media]:
            raise ValueError("Invalid DIME type")
        parts.append(fields[3])
    if offset != len(message):
        raise ValueError("Trailing DIME data")
    return parts[0].decode(), parts[1]
