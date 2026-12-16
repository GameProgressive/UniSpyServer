import socket
import threading
from contextlib import suppress
from typing import Protocol

from core.contracts.gateway import Delivery
from core.contracts.listeners import Endpoint
from frontends.library.network.datagram import Bindings, send_datagram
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
        self._bindings = Bindings()

    def track(self, family: str, key: str, channel: Channel | None):
        with self._lock:
            if channel is None:
                self._channels.pop((family, key), None)
            else:
                self._channels[family, key] = channel

    def bind(self, endpoint: Endpoint, sock: socket.socket):
        return self._bindings.bind(endpoint.family, endpoint.module, sock)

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
            elif delivery.host and delivery.port:
                sock = self._bindings.lookup(
                    endpoint.family, endpoint.module, server_ip, delivery.source_port
                )
                if sock:
                    send_datagram(sock, delivery.body, (delivery.host, delivery.port))
