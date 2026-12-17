from pydantic import ConfigDict

from core.listener import ServerConfig
from frontends.dns.aggregates.resolver import Resolver
from frontends.library.abstractions.client import ClientBase


class ListenerConfig(ServerConfig):
    resolver: Resolver
    model_config = ConfigDict(arbitrary_types_allowed=True)


class UdpClient(ClientBase):
    def on_received(self, buffer: bytes) -> None:
        assert isinstance(self.server_config, ListenerConfig)
        answer = self.server_config.resolver.resolve(buffer, tcp=False)
        if answer is not None:
            self.connection.send(answer)


class TcpClient(ClientBase):
    def on_connected(self) -> None:
        self.connection.handler.request.settimeout(10)
        self._pending = bytearray()
        super().on_connected()

    def on_received(self, buffer: bytes) -> None:
        assert isinstance(self.server_config, ListenerConfig)
        self._pending.extend(buffer)
        while len(self._pending) >= 2:
            end = 2 + int.from_bytes(self._pending[:2], "big")
            if len(self._pending) < end:
                return
            packet = bytes(self._pending[2:end])
            del self._pending[:end]
            answer = self.server_config.resolver.resolve(packet, tcp=True)
            if answer is not None:
                self.connection.send(len(answer).to_bytes(2, "big") + answer)
