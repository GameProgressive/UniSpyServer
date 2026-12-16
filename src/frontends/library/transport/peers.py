import socket
import threading
from contextlib import suppress
from ipaddress import ip_address
from typing import Protocol

from core.contracts.gateway import Delivery
from core.contracts.listeners import Endpoint
from frontends.library.network.relay.routing import fanout


class Stream(Protocol):
    def recv(self, size: int, /) -> bytes: ...
    def sendall(self, data: bytes, /) -> None: ...
    def settimeout(self, timeout: float | None, /) -> None: ...
    def shutdown(self, how: int, /) -> None: ...
    def close(self) -> None: ...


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
        # Negotiated protocol state is visible only to listeners in this group.
        self.codecs: dict[tuple[str, str], object] = {}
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

    def deliver_all(
        self, endpoint: Endpoint, server_ip: str, deliveries: list[Delivery]
    ) -> None:
        """Only dispatch recipients already authorized by the backend."""
        fanout(deliveries, lambda delivery: self.deliver(endpoint, server_ip, delivery))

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
