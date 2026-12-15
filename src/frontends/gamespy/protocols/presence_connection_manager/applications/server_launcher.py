from core.configs import CONFIG
from core.contracts.presence_connection_manager.clan import authorization, enabled
from frontends.gamespy.library.abstractions.server_launcher import (
    ServiceBase,
    ServicesFactory,
)
from frontends.gamespy.library.network.tcp_handler import TcpService
from frontends.gamespy.protocols.presence_connection_manager.applications.client import (
    Client,
)
from frontends.library.network.websocket import WebSocketListener


class Service(ServiceBase):
    def __init__(self) -> None:
        super().__init__(
            config_name="PresenceConnectionManager",
            client_cls=Client,
            network_server_cls=TcpService,
        )

    def start(self):
        if enabled():
            self._broker = WebSocketListener(
                "BFMC",
                CONFIG.backend.ws_url + "/GameSpy/PresenceConnectionManager/clans",
                self._logger,
                Client.websocket_message_callback,
            )
            self._broker.additional_headers = {"Authorization": authorization()}
            self._broker.subscribe()
        super().start()


if __name__ == "__main__":
    from frontends.gamespy.library.extentions.debug_helper import DebugHelper

    pcm = Service()
    helper = DebugHelper("./frontends/", ServicesFactory([pcm]))
    helper.start()
