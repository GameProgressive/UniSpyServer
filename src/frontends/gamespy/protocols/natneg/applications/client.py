from frontends.gamespy.library.abstractions.client import ClientBase
from frontends.gamespy.library.configs import ServerConfig
from frontends.gamespy.library.log.log_manager import LogWriter
from frontends.gamespy.library.network.udp_handler import UdpConnection

from .relay import RelayPorts


class Client(ClientBase):
    relay: RelayPorts | None = None

    @property
    def udp_socket(self):
        return self.connection.handler.request[1]

    def deliver(self, payload: bytes, cookie: int | None):
        if self.relay:
            self.relay.deliver(
                self.udp_socket,
                (self.connection.remote_ip, self.connection.remote_port),
                payload,
                cookie,
            )

    client_pool: dict[str, "Client"] = {}

    def __init__(
        self, connection: UdpConnection, server_config: ServerConfig, logger: LogWriter
    ):
        super().__init__(connection, server_config, logger)
        self.is_log_raw = True

    def _create_switcher(self, buffer: bytes):
        assert isinstance(buffer, bytes)
        from .switcher import Switcher

        return Switcher(self, buffer)
