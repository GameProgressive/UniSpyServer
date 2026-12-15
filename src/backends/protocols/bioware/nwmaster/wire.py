"""The NWN master protocol uses length-prefixed fields and little-endian words."""

import os
import struct

MAX_PACKET = 65507


def word(n: int) -> bytes:
    return struct.pack("<H", n)


def field(value: str | bytes) -> bytes:
    data = value.encode() if isinstance(value, str) else value
    if len(data) > MAX_PACKET - 8:
        raise ValueError("Field cannot fit in one datagram")
    return word(len(data)) + data


def setting(name: str, default: int) -> int:
    number = int(os.getenv("UNISPY_NWMASTER_" + name, str(default)))
    if not 1 <= number <= 2**31 - 1:
        raise ValueError("Invalid NWMaster limit")
    return number


class Reader:
    def __init__(self, data: bytes):
        self.data = data
        self.pos = 0

    def take(self, n: int) -> bytes:
        end = self.pos + n
        if end > len(self.data):
            raise ValueError("Truncated NWMaster packet")
        part = self.data[self.pos : end]
        self.pos = end
        return part

    def u16(self) -> int:
        return int.from_bytes(self.take(2), "little")

    def blob(self) -> bytes:
        return self.take(self.u16())

    def text(self, limit: int = 256, *, empty: bool = False) -> str:
        value = self.blob().decode(errors="replace")
        if "\0" in value or len(value.encode()) > limit or (not value and not empty):
            raise ValueError("Invalid NWMaster string")
        return value

    def count(self, min_size: int, maximum: int = 65535) -> range:
        n = self.u16()
        if n > maximum or n * min_size > len(self.data) - self.pos:
            raise ValueError("Invalid NWMaster list size")
        return range(n)

    def finish(self):
        if self.pos != len(self.data):
            raise ValueError("Unexpected extra NWMaster data")
