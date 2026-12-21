"""Shared Medius lobby and game server binary fields."""

from core.settings import runtime_options
import struct

from core.contracts.sony_computer_entertainment.commands import Application
from .text import fixed


def address(service: str, default_port: int) -> bytes:
    host = runtime_options.get(f"UNISPY_{service}_ADDRESS", "127.0.0.1")
    port = int(runtime_options.get(f"UNISPY_{service}_PORT", str(default_port)))
    return fixed(host, 16) + struct.pack("<H", port)


def net_info(
    service: str, world: int, session: str, access: str, *, game: bool = False
) -> bytes:
    """156-byte NetConnectionInfo with an external endpoint and NAT server."""
    target = "MLS_DME" if game else service
    return (
        struct.pack("<ii", 3 if game else 1, 1)
        + address(target, 10078 if target == "MLS" else 10079)
        + struct.pack("<2xi", 3)
        + address(f"{service}_NAT", 10070)
        + struct.pack("<2xi64x", world)
        + fixed(session, 17)
        + fixed(access, 17)
        + bytes(2)
    )


def header(payload: Application, code: int) -> bytes:
    return struct.pack("<H", code) + payload.message_id + bytes(3)


def reply(payload: Application, code: int, status: int = 0, data: bytes = b"") -> bytes:
    return header(payload, code) + struct.pack("<i", status) + data
