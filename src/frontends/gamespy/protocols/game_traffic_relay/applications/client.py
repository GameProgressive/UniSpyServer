import frontends.gamespy.protocols.natneg.applications.client as natneg
from frontends.gamespy.library.abstractions.client import ClientBase
from frontends.gamespy.library.abstractions.switcher import SwitcherBase
from frontends.gamespy.protocols.game_traffic_relay.applications.connection import (
    ConnectionListener,
)

from ..aggregates.enums import ConnectStatus


class ClientInfo:
    cookie: int | None
    status: ConnectStatus
    ping_recv_times: int

    def __init__(self) -> None:
        self.cookie = None
        self.status = ConnectStatus.WAITING_FOR_ANOTHER
        self.ping_recv_times = 0


class Client(ClientBase):
    info: ClientInfo
    listener = ConnectionListener()

    def on_received(self, buffer: bytes) -> None:
        # A UDP worker creates a transient client for each incoming packet.
        with self.listener.lock:
            saved = self.listener.endpoints.get(self.connection.ip_endpoint, self)
            ClientBase.on_received(saved, buffer)

    def __init__(
        self,
        connection: natneg.UdpConnection,
        server_config: natneg.ServerConfig,
        logger: natneg.LogWriter,
    ):
        super().__init__(connection, server_config, logger)
        self.info = ClientInfo()

    def _create_switcher(self, buffer: bytes) -> SwitcherBase:
        from frontends.gamespy.protocols.game_traffic_relay.applications.switcher import (
            Switcher,
        )

        return Switcher(self, buffer)
