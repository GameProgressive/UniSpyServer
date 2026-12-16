"""The NWN master protocol uses length-prefixed fields and little-endian words."""

from core.settings import runtime_options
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
    number = int(runtime_options.get("UNISPY_NWMASTER_" + name, str(default)))
    if not 1 <= number <= 2**31 - 1:
        raise ValueError("Invalid NWMaster limit")
    return number
