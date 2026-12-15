"""One reader per stream, serialized writes, and process-local peer routing."""

import os
import socket
import socketserver
import threading
from contextlib import suppress
from ipaddress import ip_address
from time import monotonic
from typing import Protocol
from uuid import UUID, uuid4

from pydantic import TypeAdapter

from core.contracts.ea.blaze import frame_size
from core.contracts.gateway import Delivery, Request, Response
from core.contracts.listeners import ENDPOINTS, Endpoint
from frontends.gateway import rpc
from frontends.library.network.http_wire import RateLimit
from frontends.ssl_edge.config import EdgeConfig
from frontends.ssl_edge.edge import TlsAcceptor


class Stream(Protocol):
    def recv(self, size: int, /) -> bytes: ...
    def sendall(self, data: bytes, /) -> None: ...
    def settimeout(self, timeout: float | None, /) -> None: ...
    def shutdown(self, how: int, /) -> None: ...
    def close(self) -> None: ...


def tls_for(endpoint: Endpoint) -> TlsAcceptor | None:
    if endpoint.transport == "np":
        cert, key = (
            os.getenv("UNISPY_NP_TLS_CERT", ""),
            os.getenv("UNISPY_NP_TLS_KEY", ""),
        )
        legacy = False
    elif endpoint.transport == "blaze" or endpoint.module == "fesl":
        name = "BLAZE_REDIRECTOR" if endpoint.transport == "blaze" else "FESL"
        if name == "FESL" and not TypeAdapter(bool).validate_python(
            os.getenv("UNISPY_FESL_TLS", "off")
        ):
            return None
        cert, key = (
            os.getenv(f"UNISPY_{name}_TLS_{kind}_FILE", "") for kind in ("CERT", "KEY")
        )
        legacy = TypeAdapter(bool).validate_python(
            os.getenv(f"UNISPY_{name}_ALLOW_LEGACY", "0")
        )
    else:
        return None
    if not cert or not key:
        raise ValueError(f"TLS certificate and key required for {endpoint.module}")
    return TlsAcceptor(
        EdgeConfig.model_validate(
            {"default_identity": (cert, key), "allow_legacy": legacy}
        )
    )


def packet_size(endpoint: Endpoint, buffer: bytearray) -> int | None:
    size = None
    if endpoint.transport == "ea" and len(buffer) >= 12:
        size = int.from_bytes(buffer[8:12], "big")
        if size < 12 or not buffer[:4].isalnum():
            raise ValueError("Invalid EA packet")
    elif endpoint.transport == "medius" and len(buffer) >= 3:
        length = int.from_bytes(buffer[1:3], "little")
        if length > 8192:
            raise ValueError("Oversized Medius payload")
        size = 3 + length + (4 if buffer[0] & 128 else 0)
    elif endpoint.transport == "np" and len(buffer) >= 5:
        size = int.from_bytes(buffer[3:5], "little")
        if size < 13:
            raise ValueError("Invalid NP length")
    elif endpoint.transport == "blaze":
        size = frame_size(buffer)
    if size is not None and size > endpoint.limit:
        raise ValueError("Oversized frame")
    return size


class Channel:
    def __init__(self, stream: Stream):
        self.stream = stream
        self.lock = threading.Lock()

    def send(self, data: bytes, close=False) -> None:
        with self.lock:
            if data:
                self.stream.sendall(data)
            if close:
                self.stream.shutdown(socket.SHUT_RDWR)


class Peers:
    """The trusted backend addresses TCP peers only by unguessable connection IDs."""

    def __init__(self):
        self._lock = threading.Lock()
        self._channels: dict[tuple[str, str], Channel] = {}
        self._sockets: dict[tuple[str, str, int], socket.socket] = {}

    def track(self, family: str, key: str, channel: Channel | None):
        with self._lock:
            if channel is None:
                self._channels.pop((family, key), None)
            else:
                self._channels[family, key] = channel

    def bind(self, endpoint: Endpoint, sock: socket.socket):
        host, port = sock.getsockname()[:2]
        with self._lock:
            self._sockets[endpoint.module, host, port] = sock

    def deliver(self, endpoint: Endpoint, server_ip: str, delivery: Delivery) -> None:
        with suppress(OSError):
            if delivery.connection_id:
                with self._lock:
                    channel = self._channels.get(
                        (endpoint.family, delivery.connection_id)
                    )
                if channel:
                    channel.send(delivery.body, delivery.close)
            elif delivery.host and delivery.port and len(delivery.body) <= 65507:
                address = ip_address(delivery.host)
                if (
                    address.is_unspecified
                    or address.is_multicast
                    or delivery.host == "255.255.255.255"
                ):
                    return
                with self._lock:
                    sock = self._sockets.get(
                        (endpoint.module, server_ip, delivery.source_port)
                    ) or self._sockets.get(
                        (
                            endpoint.module,
                            "::" if ":" in server_ip else "0.0.0.0",
                            delivery.source_port,
                        )
                    )
                if sock:
                    sock.sendto(delivery.body, (delivery.host, delivery.port))


class Datagram(socketserver.BaseRequestHandler):
    name: str
    server_id: UUID
    peers: Peers
    rate: RateLimit

    def handle(self):
        data, sock = self.request
        spec = ENDPOINTS[self.name]
        host, port = sock.getsockname()[:2]
        ip, source = self.client_address[:2]
        if not data or len(data) > spec.limit or not self.rate.accept(ip):
            return
        response = rpc.exchange(
            self.name,
            Request(
                method="UDP",
                path=spec.path,
                client_ip=ip,
                client_port=source,
                server_ip=host,
                server_port=port,
                body=data,
            ),
            self.server_id,
        )
        if response.status == 200:
            if response.body and len(response.body) <= 65507:
                with suppress(OSError):
                    sock.sendto(response.body, self.client_address)
            for recipient in response.deliveries:
                self.peers.deliver(spec, host, recipient)


class Connection(socketserver.BaseRequestHandler):
    name: str
    server_id: UUID
    peers: Peers
    rate: RateLimit
    tls: TlsAcceptor | None

    def _process(self, method: str, body: bytes = b"") -> bool:
        message = self.template.model_copy(update={"method": method, "body": body})
        response: Response = rpc.exchange(self.name, message, self.server_id)
        if response.status >= 400:
            return False
        if response.body and method != "CLOSE":
            self.channel.send(response.body)
        for delivery in response.deliveries:
            self.peers.deliver(self.spec, message.server_ip, delivery)
        return not response.close

    def _run(self, stream: Stream):
        spec = self.spec
        ladder = spec.transport == "ladder"
        if not ladder and spec.transport != "blaze" and not self._process("OPEN"):
            return
        buffer = bytearray()
        heartbeat = spec.transport in ("ea", "np")
        tick = monotonic() + 30
        deadline = monotonic() + (10 if ladder else 300)
        while (now := monotonic()) < deadline:
            if heartbeat and now >= tick:
                if not self._process("TICK"):
                    return
                tick = now + 30
            stream.settimeout(
                max(0.001, min(deadline, tick if heartbeat else deadline) - now)
            )
            try:
                data = stream.recv(16384)
            except TimeoutError:
                continue
            if not data:
                if ladder and buffer:
                    self._process("TCP", bytes(buffer))
                return
            buffer.extend(data)
            if ladder:
                if len(buffer) > spec.limit:
                    return
                continue
            while (size := packet_size(spec, buffer)) is not None and len(
                buffer
            ) >= size:
                frame = bytes(buffer[:size])
                del buffer[:size]
                if not self._process("TCP", frame):
                    return
                deadline = monotonic() + 300
            if len(buffer) > spec.limit:
                return

    def handle(self):
        ip, port = self.client_address[:2]
        if not self.rate.accept(ip):
            return
        self.spec = spec = ENDPOINTS[self.name]
        host, local_port = self.request.getsockname()[:2]
        key = uuid4().hex
        self.template = Request(
            method="OPEN",
            path=spec.path,
            client_ip=ip,
            client_port=port,
            server_ip=host,
            server_port=local_port,
            connection_id=key,
        )
        try:
            stream: Stream = (
                self.tls.accept(self.request)[0] if self.tls else self.request
            )
        except (OSError, ValueError):
            return
        self.channel = Channel(stream)
        self.peers.track(spec.family, key, self.channel)
        try:
            self._run(stream)
        except (OSError, ValueError, EOFError):
            pass
        finally:
            self.peers.track(spec.family, key, None)
            if spec.transport not in ("ladder", "blaze"):
                self._process("CLOSE")
            if self.tls:
                stream.close()
