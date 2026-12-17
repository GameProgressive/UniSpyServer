"""Opt-in console SSLv3/TLS 1.0 termination for isolated legacy deployments.

Only the four RSA suites used by supported legacy clients are implemented.
Modern clients must use the standard library TLS listener.
"""

import hmac
import io
import secrets
import socket
import time
from pathlib import Path
from typing import NamedTuple

from cryptography import x509
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

from .legacy_hello import (
    MAX_HANDSHAKE,
    SSL3,
    TLS10,
    VERSIONS,
    ClientHello,
    handshake_complete,
    peek_hello,
    time_left,
)
from .legacy_records import (
    ALERT,
    APPLICATION,
    CHANGE_CIPHER,
    HANDSHAKE,
    MAX_PLAIN,
    RecordCipher,
    finished,
    keys,
    message,
    record,
)

__all__ = ["ClientHello", "Identity", "LegacySocket", "accept", "peek_hello"]


class Identity(NamedTuple):
    certificate: bytes
    key: rsa.RSAPrivateKey

    @classmethod
    def load(cls, cert_file: str | Path, key_file: str | Path) -> "Identity":
        key = serialization.load_pem_private_key(
            Path(key_file).read_bytes(), password=None
        )
        raw = Path(cert_file).read_bytes()
        chain = (
            x509.load_pem_x509_certificates(raw)
            if b"-----BEGIN CERTIFICATE-----" in raw
            else [x509.load_der_x509_certificate(raw)]
        )
        if (
            not isinstance(key, rsa.RSAPrivateKey)
            or not chain
            or chain[0].public_key() != key.public_key()
        ):
            raise ValueError(
                "Console identity requires a matching RSA certificate and key"
            )
        data = bytearray()
        for cert in chain:
            der = cert.public_bytes(serialization.Encoding.DER)
            if len(data) + 3 + len(der) + 7 > MAX_PLAIN:
                raise ValueError("Console certificate chain exceeds one TLS record")
            data.extend(len(der).to_bytes(3) + der)
        return cls(message(11, len(data).to_bytes(3) + data), key)


def _exact(sock: socket.socket, size: int, deadline: float | None = None) -> bytes:
    data = bytearray()
    while len(data) < size:
        if deadline is not None:
            sock.settimeout(time_left(deadline))
        packet = sock.recv(size - len(data))
        if not packet:
            raise ConnectionError("Unexpected EOF in TLS session")
        data.extend(packet)
    return bytes(data)


def _handshake_record(
    sock: socket.socket, kind: int, limit: int, deadline: float
) -> bytes:
    head = _exact(sock, 5, deadline)
    size = int.from_bytes(head[3:])
    if head[0] != kind or head[1:3] not in VERSIONS or not 0 < size <= limit:
        raise OSError("Invalid TLS handshake record")
    return _exact(sock, size, deadline)


def _exchange(
    sock: socket.socket, version: bytes, key: rsa.RSAPrivateKey, deadline: float
) -> bytes:
    payload = bytearray()
    while True:
        payload.extend(
            _handshake_record(sock, HANDSHAKE, MAX_HANDSHAKE - len(payload), deadline)
        )
        if handshake_complete(payload, 16):
            break
    size = (key.key_size + 7) // 8
    extra = 2 if version == TLS10 else 0
    if len(payload) != 4 + extra + size or (
        extra and int.from_bytes(payload[4:6]) != size
    ):
        raise OSError("Invalid key exchange length")
    return bytes(payload)


def _premaster(key: rsa.RSAPrivateKey, ciphertext: bytes, version: bytes) -> bytes:
    # Random fallback for invalid PKCS#1, length or version. Report failure
    # only when verifying the client's encrypted Finished record.
    fallback = secrets.token_bytes(48)
    try:
        value = key.decrypt(ciphertext, padding.PKCS1v15())
    except ValueError:
        value = b""
    valid = (len(value) == 48) & hmac.compare_digest(value[:2], version)
    candidate = value[:48].ljust(48, b"\0")
    return (fallback, candidate)[int(valid)]


def accept(
    sock: socket.socket, hello: ClientHello, identity: Identity, timeout: float
) -> "LegacySocket":
    if hello.path == "modern" or not hello.suite:
        raise OSError("Client requires modern TLS")
    previous = sock.gettimeout()
    deadline = time.monotonic() + timeout
    try:
        _exact(sock, hello.consumed, deadline)
        version = SSL3 if hello.path in ("gamespy_sdk", "ntr_nitro") else TLS10
        random = secrets.token_bytes(32)
        body = version + random + b"\0" + hello.suite.to_bytes(2) + b"\0"
        if hello.secure_renegotiation:
            # Signal an initial handshake under RFC 5746. Renegotiation
            # requests after Finished are always refused.
            body += b"\0\x05\xff\x01\0\x01\0"
        flight = (message(2, body), identity.certificate, message(14, b""))
        sock.settimeout(time_left(deadline))
        sock.sendall(b"".join(record(HANDSHAKE, version, m) for m in flight))
        exchange = _exchange(sock, version, identity.key, deadline)
        transcript = hello.transcript + b"".join(flight) + exchange
        if _handshake_record(sock, CHANGE_CIPHER, 1, deadline) != b"\x01":
            raise OSError("Invalid ChangeCipherSpec")
        encrypted = _handshake_record(sock, HANDSHAKE, MAX_HANDSHAKE, deadline)
        pre = _premaster(
            identity.key, exchange[4 if version == SSL3 else 6 :], hello.version
        )
        master, reader, writer = keys(version, hello.suite, pre, hello.random, random)
        expected = finished(version, master, transcript, server=False)
        try:
            client = reader.open(HANDSHAKE, encrypted)
        except OSError:
            client = b""
        if not hmac.compare_digest(expected, client):
            raise OSError("Invalid TLS Finished")
        reply = finished(version, master, transcript + client, server=True)
        sock.settimeout(time_left(deadline))
        sock.sendall(
            record(CHANGE_CIPHER, version, b"\x01") + writer.seal(HANDSHAKE, reply)
        )
        return LegacySocket(sock, reader, writer)
    finally:
        sock.settimeout(previous)


class LegacySocket:
    """Blocking socket adapter with one reader and one writer per connection."""

    def __init__(self, sock: socket.socket, reader: RecordCipher, writer: RecordCipher):
        self.sock = sock
        self.reader = reader
        self.writer = writer
        self.buffer = b""
        self.eof = False
        self.sent_close = False

    def makefile(self, mode: str, buffering: int = -1) -> io.BufferedReader:
        """Provide the binary reader used by StreamRequestHandler."""
        if mode != "rb":
            raise ValueError("Legacy TLS supports binary readers only")
        stream = self

        class Reader(io.RawIOBase):
            def readable(self) -> bool:
                return True

            def readinto(self, buffer):
                view = memoryview(buffer).cast("B")
                chunk = stream.recv(len(view))
                view[: len(chunk)] = chunk
                return len(chunk)

        return io.BufferedReader(
            Reader(), buffering if buffering > 0 else io.DEFAULT_BUFFER_SIZE
        )

    def pending(self) -> int:
        return len(self.buffer)

    def getsockname(self):
        return self.sock.getsockname()

    def fileno(self) -> int:
        return self.sock.fileno()

    def settimeout(self, timeout: float | None) -> None:
        self.sock.settimeout(timeout)

    def gettimeout(self) -> float | None:
        return self.sock.gettimeout()

    def recv(self, size: int) -> bytes:
        if size < 0:
            raise ValueError("Negative receive size")
        if not size or self.eof:
            return b""
        timeout = self.sock.gettimeout()
        if timeout is None:
            return self._recv(size, None)
        try:
            return self._recv(size, time.monotonic() + timeout)
        finally:
            self.sock.settimeout(timeout)

    def _recv(self, size: int, deadline: float | None) -> bytes:
        for _ in range(32):
            if self.buffer:
                break
            header = _exact(self.sock, 5, deadline)
            kind, version, length = header[0], header[1:3], int.from_bytes(header[3:])
            if (
                kind not in (ALERT, APPLICATION)
                or version != self.reader.version
                or length > self.reader.limit
            ):
                raise OSError("Invalid protected TLS header")
            data = self.reader.open(kind, _exact(self.sock, length, deadline))
            if kind == APPLICATION:
                self.buffer = data
            else:
                if not data or len(data) % 2 or any(level != 1 for level in data[::2]):
                    raise OSError("Invalid or fatal TLS alert")
                if 0 in data[1::2]:
                    self.eof = True
                    return b""
        if not self.buffer:
            raise OSError("Too many empty TLS records")
        out, self.buffer = self.buffer[:size], self.buffer[size:]
        return out

    def sendall(self, data: bytes) -> None:
        if self.sent_close:
            raise BrokenPipeError("TLS write side closed")
        for start in range(0, len(data), MAX_PLAIN):
            self.sock.sendall(
                self.writer.seal(APPLICATION, data[start : start + MAX_PLAIN])
            )

    def shutdown(self, how: int) -> None:
        if how == socket.SHUT_WR and not self.sent_close:
            self.sent_close = True
            self.sock.sendall(self.writer.seal(ALERT, b"\x01\0"))
        self.sock.shutdown(how)

    def close(self) -> None:
        self.sock.close()
