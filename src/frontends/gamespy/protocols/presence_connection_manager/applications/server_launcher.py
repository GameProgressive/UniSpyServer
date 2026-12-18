from core.configs import CONFIG
from core.contracts.presence_connection_manager import notifications
from core.contracts.presence_connection_manager.clan import authorization, enabled
from frontends.gamespy.library.abstractions.server_launcher import (
    ServiceBase,
    ServicesFactory,
)
from frontends.gamespy.library.network.tcp_handler import TcpService
from frontends.library.network.websocket import WebSocketListener

from .client import (
    Client,
)


class Service(ServiceBase):
    def __init__(self) -> None:
        super().__init__(
            config_name="PresenceConnectionManager",
            client_cls=Client,
            network_server_cls=TcpService,
        )

    def start(self):
        if notifications.enabled():
            self._presence = WebSocketListener(
                "GPCM",
                CONFIG.frontend.backend.ws_url
                + f"/GameSpy/PresenceConnectionManager/presence?server_id={self.config.server_id}",
                self._logger,
                lambda message: Client.deliver(notifications.verified(message)),
            )
            self._presence.additional_headers = {
                "Authorization": notifications.authorization()
            }
            self._presence.subscribe()
        if enabled():
            self._broker = WebSocketListener(
                "BFMC",
                CONFIG.frontend.backend.ws_url
                + f"/GameSpy/PresenceConnectionManager/clans?server_id={self.config.server_id}",
                self._logger,
                Client.websocket_message_callback,
            )
            self._broker.additional_headers = {"Authorization": authorization()}
            self._broker.subscribe()
        super().start()


if __name__ == "__main__":
    from frontends.library.extentions.debug_helper import DebugHelper

    pcm = Service()
    helper = DebugHelper("./frontends/", ServicesFactory([pcm]))
    helper.start()
