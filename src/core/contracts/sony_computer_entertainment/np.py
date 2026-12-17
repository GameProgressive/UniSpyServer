"""Compatibility frames and unsigned NP server tickets for local clients."""

import struct
import time
from enum import IntEnum

HEADER = struct.Struct("<BHHQ")
MAX_PAYLOAD = 65535 - HEADER.size
GREETING = HEADER.pack(3, 0, 17, 0) + struct.pack("<I", 15)


class Result(IntEnum):
    OK = 0
    MALFORMED = 1
    INVALID = 2
    INVALID_INPUT = 3
    ONLINE = 6
    UNKNOWN_NAME = 7
    INVALID_PASSWORD = 8
    NAME_TAKEN = 11
    EMAIL_TAKEN = 13
    STORAGE_ERROR = 16
    NOT_FOUND = 18
    BLOCKED = 19
    ALREADY_FRIEND = 20
    UNSUPPORTED = 21


def packet(kind: int, command: int, sequence: int, payload: bytes) -> bytes:
    if len(payload) > MAX_PAYLOAD:
        raise ValueError("Frame too long")
    return HEADER.pack(kind, command, len(payload) + HEADER.size, sequence) + payload


def string(value: str) -> bytes:
    return value.encode() + b"\0"


def names(data: bytes, count: int, *, allow_last_empty: bool = False) -> list[str]:
    parts = data.split(b"\0", count)
    if len(parts) != count + 1 or not all(parts[: count - int(allow_last_empty)]):
        raise ValueError("Missing NP string")
    return [part.decode() for part in parts[:count]]


def notification(command: int, name: str, online: bool = False) -> bytes:
    payload = string(name)
    if command == 10:
        payload = struct.pack("<BQ", online, time.time_ns()) + payload
    elif command == 8:
        payload = bytes([online]) + payload
    return packet(2, command, 0, payload)


def _field(kind: int, data: bytes = b"") -> bytes:
    return struct.pack(">HH", kind, len(data)) + data


def ticket(
    user_id: int, name: str, service: bytes, cookie: bytes, serial: int
) -> bytes:
    """Serialize version 2.1 TLVs with a zero signature for the compatibility client."""
    issued = int(time.time() * 1000) - 60000
    claims = b"".join(
        (
            _field(8, str(serial).encode().ljust(20, b"\0")),
            _field(1, bytes([0x33]) * 4),
            _field(7, struct.pack(">Q", issued)),
            _field(7, struct.pack(">Q", issued + 900000)),
            _field(2, struct.pack(">Q", user_id)),
            _field(4, name.encode().ljust(32, b"\0")),
            _field(8, b"br\0\0"),
            _field(4, b"un\0\0"),
            _field(8, service[:24].ljust(24, b"\0")),
            _field(1, bytes(4)),
            _field(8, cookie) if cookie else b"",
            _field(0),
            _field(0),
        )
    )
    blob = _field(0x3000, claims) + _field(
        0x3002, _field(8, bytes(4)) + _field(8, bytes(56))
    )
    return struct.pack(">II", 0x21010000, len(blob)) + blob
