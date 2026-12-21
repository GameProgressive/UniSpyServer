import re
from ipaddress import ip_address

_DNS_LABEL = re.compile(r"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?")


def _tag(name: str, kind: int) -> bytes:
    # Fire's TDF tags pack four six-bit characters, followed by the type.
    packed = sum((ord(c) - 32) << (18 - 6 * i) for i, c in enumerate(name))
    return packed.to_bytes(3, "big") + bytes([kind])


def _varint(value: int) -> bytes:
    if value < 0:
        raise ValueError("Expected an unsigned TDF integer")
    # Bit 6 of the first byte is reserved for the sign.
    out = bytearray([value & 0x3F])
    value >>= 6
    while value:
        out[-1] |= 0x80
        out.append(value & 0x7F)
        value >>= 7
    return bytes(out)


def instance_payload(host: str, port: int, secure: bool) -> bytes:
    if not 1 <= port <= 65535 or not 1 <= len(host) <= 254:
        raise ValueError("Invalid server address")
    try:
        ip_address(host)
    except ValueError:
        if not all(
            _DNS_LABEL.fullmatch(label) for label in host.removesuffix(".").split(".")
        ):
            raise ValueError("Invalid Blaze hostname") from None
    if "%" in host:
        raise ValueError("Scoped addresses cannot be advertised")
    endpoint = host.encode("ascii") + b"\0"
    return (
        _tag("ADDR", 6)
        + b"\0"
        + _tag("VALU", 3)
        + _tag("HOST", 1)
        + _varint(len(endpoint))
        + endpoint
        + _tag("PORT", 0)
        + _varint(port)
        + b"\0"
        + _tag("SECU", 0)
        + bytes([secure])
    )
