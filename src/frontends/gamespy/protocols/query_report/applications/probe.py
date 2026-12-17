"""Optional return-path check for a reporting game server's observed UDP endpoint."""

import secrets
import socket
import threading
from ipaddress import IPv4Address
from time import monotonic

from core.settings import runtime_options

_slots = threading.BoundedSemaphore(32)


def _qr1(sock: socket.socket, key: bytes, deadline: float) -> bool:
    echo = str(int.from_bytes(key, "big")).encode()
    sock.send(b"\\status\\\\echo\\" + echo)
    query = None
    packets = set()
    last = None
    echoed = False
    size = 0
    for _ in range(128):
        sock.settimeout(max(0, deadline - monotonic()))
        packet = sock.recv(65536).removesuffix(b"\0")
        size += len(packet)
        if size > 65536 or b"\0" in packet:
            return False
        body, _, suffix = packet.rpartition(b"\\queryid\\")
        number, _, part = suffix.partition(b".")
        if (
            not number.isdigit()
            or len(number) > 10
            or not part.isdigit()
            or len(part) > 3
        ):
            return False
        index = int(part)
        if not 1 <= index <= 128 or query not in (None, number) or index in packets:
            return False
        query = number
        packets.add(index)
        if body.endswith(b"\\final\\"):
            if last is not None:
                return False
            last = index
            body = body[:-7]
        if body:
            tokens = body[1:].split(b"\\")
            if not body.startswith(b"\\") or len(tokens) % 2:
                return False
            for field, value in zip(tokens[::2], tokens[1::2]):
                if field == b"echo":
                    if value != echo:
                        return False
                    echoed = True
        if last is not None:
            if max(packets) > last:
                return False
            if len(packets) == last:
                return echoed
    return False


def _qr2(sock: socket.socket, key: bytes, deadline: float) -> bool:
    sock.send(b"\xfe\xfd\x09" + key)
    sock.settimeout(max(0, (deadline - monotonic()) / 2))
    challenge = b""
    try:
        reply = sock.recv(128)
    except TimeoutError:
        # Earlier QR2 implementations do not implement the pre-query challenge.
        pass
    else:
        if not reply.startswith(b"\x09" + key):
            return False
        value = reply[5:].partition(b"\0")[0].strip()
        if not value.removeprefix(b"-").isdigit():
            return False
        challenge = int(value).to_bytes(4, "big", signed=True)
    sock.settimeout(max(0, deadline - monotonic()))
    sock.send(b"\xfe\xfd\0" + key + challenge + b"\0\0\0")
    return sock.recv(65536).startswith(b"\0" + key)


def reachable(ip: str, port: int, version: int) -> bool:
    if runtime_options.get("UNISPY_QR_QUERY_PROBE", "0") != "1":
        return True
    address = IPv4Address(ip)
    if not address.is_global or address.is_multicast:
        return True
    if not _slots.acquire(blocking=False):
        return False
    try:
        # Only use the UDP sender. Never use addresses or ports from game fields.
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect((str(address), port))
            check = _qr1 if version == 1 else _qr2
            return check(sock, secrets.token_bytes(4), monotonic() + 0.75)
    except (OSError, ValueError, OverflowError):
        return False
    finally:
        _slots.release()
