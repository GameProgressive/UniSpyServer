"""Bounded ClientHello classification without consuming bytes from the socket."""

import re
import socket
import time
from typing import NamedTuple

SSL3 = b"\x03\x00"
TLS10 = b"\x03\x01"
VERSIONS = (SSL3, TLS10, b"\x03\x02", b"\x03\x03")
MAX_HANDSHAKE = 4096
RC4_MD5, RC4_SHA, AES128_SHA, AES256_SHA = 4, 5, 47, 53


class ClientHello(NamedTuple):
    path: str
    framing: str
    sni: str | None
    suite: int
    version: bytes
    random: bytes
    transcript: bytes
    consumed: int
    secure_renegotiation: bool = False


def time_left(deadline: float) -> float:
    duration = deadline - time.monotonic()
    if duration <= 0:
        raise TimeoutError("SSL handshake deadline exceeded")
    return duration


def handshake_complete(payload: bytearray, expected: int) -> bool:
    if not payload or payload[0] != expected:
        raise OSError("Unexpected handshake type")
    if len(payload) < 4:
        return False
    size = 4 + int.from_bytes(payload[1:4])
    if not len(payload) <= size <= MAX_HANDSHAKE:
        raise OSError("Invalid handshake message length")
    return len(payload) == size


class _Reader:
    def __init__(self, data: bytes):
        self.data = data

    def take(self, length: int) -> bytes:
        if length > len(self.data):
            raise OSError("Truncated ClientHello")
        value, self.data = self.data[:length], self.data[length:]
        return value

    def vector(self, width: int = 2) -> bytes:
        return self.take(int.from_bytes(self.take(width)))

    def end(self) -> None:
        if self.data:
            raise OSError("Unexpected trailing ClientHello fields")


def _sni(data: bytes) -> str:
    extension = _Reader(data)
    names = _Reader(extension.vector())
    extension.end()
    name_type, name = names.take(1), names.vector()
    names.end()
    if (
        name_type != b"\0"
        or len(name) > 253
        or any(
            not re.fullmatch(rb"[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?", label)
            for label in name.split(b".")
        )
    ):
        raise OSError("Invalid server name")
    return name.decode("ascii").lower()


def _select(
    minor: int, suites: list[int], compat: bool, dnas: bool = False
) -> tuple[str, int]:
    if minor == 0:
        if not compat and suites == [RC4_MD5]:
            return "gamespy_sdk", RC4_MD5
        path, preference = "ntr_nitro", [RC4_SHA, RC4_MD5]
    elif minor == 1 and not compat and (RC4_SHA in suites or RC4_MD5 in suites):
        path, preference = "twl_dsi", [RC4_SHA, RC4_MD5]
    elif dnas:
        path, preference = "sce_dnas", [RC4_MD5, RC4_SHA]
    else:
        path = "rvl_wii"
        preference = [RC4_MD5, RC4_SHA] + [
            i for i in suites if i in (AES128_SHA, AES256_SHA)
        ]
    for cipher in preference:
        if cipher in suites:
            return path, cipher
    if compat:
        raise OSError("Unsupported console cipher suite")
    return "modern", 0


def _compatible(body: bytes) -> ClientHello:
    # SSLv2-compatible framing of SSLv3/TLS ClientHello, never SSLv2 records.
    reader = _Reader(body)
    if reader.take(1) != b"\x01":
        raise OSError("Invalid compatible ClientHello")
    version = reader.take(2)
    if version not in (SSL3, TLS10):
        raise OSError("Invalid console version")
    cipher_len, session_len, challenge_len = (
        int.from_bytes(reader.take(2)) for _ in range(3)
    )
    if cipher_len % 3 or session_len > 32 or not 16 <= challenge_len <= 32:
        raise OSError("Invalid compatible ClientHello layout")
    specs = reader.take(cipher_len)
    reader.take(session_len)
    random = reader.take(challenge_len).rjust(32, b"\0")
    reader.end()
    suites = [int.from_bytes(specs[i : i + 3]) for i in range(0, cipher_len, 3)]
    dnas = 0x66 in suites and any(i > 0xFFFF for i in suites)
    path, suite = _select(version[1], suites, True, dnas)
    return ClientHello(
        path, "sslv2_compatible", None, suite, version, random, body, len(body) + 2
    )


def _record_hello(payload: bytes, consumed: int) -> ClientHello:
    reader = _Reader(payload[4:])
    version = reader.take(2)
    random = reader.take(32)
    if version not in VERSIONS or len(reader.vector(1)) > 32:
        raise OSError("Invalid client version or session")
    specs = reader.vector()
    if not specs or len(specs) % 2 or 0 not in reader.vector(1):
        raise OSError("Invalid cipher suites or compression")
    suites = [int.from_bytes(specs[i : i + 2]) for i in range(0, len(specs), 2)]
    extensions = _Reader(reader.vector() if reader.data else b"")
    reader.end()
    seen: set[int] = set()
    sni = None
    while extensions.data:
        kind = int.from_bytes(extensions.take(2))
        if kind in seen:
            raise OSError("Duplicate ClientHello extension")
        seen.add(kind)
        data = extensions.vector()
        if kind == 0:
            sni = _sni(data)
        if kind == 0xFF01 and data != b"\x00":
            raise OSError("Renegotiation is disabled")
    # ALPN, supported_versions, PSK modes and key_share identify modern stacks.
    # Do not divert a TLS 1.2 client offering ECDHE alongside older RSA suites.
    if seen.intersection({16, 43, 45, 51}) or (
        version[1] >= 3 and any(s >> 8 in (0xC0, 0xCC, 0x13) for s in suites)
    ):
        path, suite = "modern", 0
    else:
        path, suite = _select(version[1], suites, False)
    return ClientHello(
        path,
        "tls_record",
        sni,
        suite,
        version,
        random,
        payload,
        consumed,
        0xFF in suites or 0xFF01 in seen,
    )


def peek_hello(sock: socket.socket, timeout: float) -> ClientHello:
    """Peek a fragmented first handshake, preserving it for either TLS implementation."""
    previous = sock.gettimeout()
    deadline = time.monotonic() + timeout
    payload = bytearray()
    offset = 0
    try:
        while True:
            sock.settimeout(time_left(deadline))
            # At most one five-byte record header per byte of handshake.
            wire = sock.recv(6 * MAX_HANDSHAKE, socket.MSG_PEEK)
            if not wire:
                raise ConnectionError("EOF during ClientHello")
            if wire[0] & 0x80:
                if len(wire) >= 2:
                    size = int.from_bytes(wire[:2]) & 0x7FFF
                    if not 9 <= size <= MAX_HANDSHAKE:
                        raise OSError("Invalid compatible ClientHello length")
                    if len(wire) >= 2 + size:
                        return _compatible(wire[2 : 2 + size])
            elif wire[0] != 22:
                raise OSError("Expected ClientHello")
            else:
                while offset + 5 <= len(wire):
                    head = wire[offset : offset + 5]
                    size = int.from_bytes(head[3:])
                    if (
                        head[0] != 22
                        or head[1:3] not in VERSIONS
                        or not 0 < size <= MAX_HANDSHAKE - len(payload)
                    ):
                        raise OSError("Invalid handshake fragment")
                    end = offset + 5 + size
                    if end > len(wire):
                        break
                    payload.extend(wire[offset + 5 : end])
                    offset = end
                    if handshake_complete(payload, 1):
                        return _record_hello(bytes(payload), offset)
            # MSG_PEEK keeps incomplete fragments readable.
            time.sleep(min(0.005, time_left(deadline)))
    finally:
        sock.settimeout(previous)
