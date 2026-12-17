"""FESL and Theater share a twelve-byte, network-order frame header."""

import struct
from collections.abc import Mapping

from pydantic import BaseModel, Field

HEADER = struct.Struct(">4sII")
MAX_FRAME = 16 * 1024


class Frame(BaseModel):
    kind: str
    identifier: int
    fields: dict[str, str] = Field(repr=False)

    def get(self, key: str, default: str = "") -> str:
        key = key.lower()
        for original, value in self.fields.items():
            if original.lower() == key:
                return value
        return default

    @property
    def tid(self) -> str:
        return self.get("TID", "0")


def decode(data: bytes) -> Frame:
    """Only accept a complete frame. The listener separates coalesced packets."""
    if not HEADER.size <= len(data) <= MAX_FRAME:
        raise ValueError("Invalid EA packet size")
    kind, identifier, length = HEADER.unpack_from(data)
    if length != len(data) or not kind.isalnum():
        raise ValueError("Invalid EA frame header")
    fields: dict[str, str] = {}
    seen = set()
    body = data[HEADER.size :].removesuffix(b"\0")
    if b"\0" in body:
        raise ValueError("Unexpected NUL")
    for raw in body.split(b"\n"):
        name, separator, value = raw.removesuffix(b"\r").partition(b"=")
        if b"\r" in name or b"\r" in value:
            raise ValueError("Unexpected carriage return")
        if separator:
            key = name.decode("utf-8", "replace")
            if key.lower() not in seen:
                fields[key] = value.decode("utf-8", "replace")
                seen.add(key.lower())
    return Frame(kind=kind.decode(), identifier=identifier, fields=fields)


def encode(kind: str, identifier: int, fields: Mapping[str, object]) -> bytes:
    code = kind.encode("ascii")
    if len(code) != 4 or not code.isalnum():
        raise ValueError("Invalid EA command")
    body = bytearray()
    for name, value in fields.items():
        line = f"{name}={value}"
        if "=" in name or any(c in line for c in "\r\n\0"):
            raise ValueError("Invalid EA field")
        body.extend(line.encode("utf-8"))
        body.append(10)
        if len(body) + HEADER.size + 1 > MAX_FRAME:
            raise ValueError("EA frame too large")
    body.append(0)
    return HEADER.pack(code, identifier, HEADER.size + len(body)) + body
