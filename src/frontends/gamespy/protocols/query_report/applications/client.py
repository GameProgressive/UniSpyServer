from collections import OrderedDict
from time import monotonic

from core.contracts.query_report.forwarding import ForwardedMessage
from frontends.gamespy.library.abstractions.client import ClientBase
from frontends.gamespy.library.abstractions.connections import ConnectionBase
from frontends.gamespy.library.configs import ServerConfig
from frontends.gamespy.library.log.log_manager import LogWriter


class Client(ClientBase):
    """
    v1 protocol request is send with different packet, the \\final\\ tells whether request is finished
    """

    pool: dict[str, "Client"] = {}
    is_log_raw: bool

    def __init__(
        self, connection: ConnectionBase, server_config: ServerConfig, logger: LogWriter
    ):
        super().__init__(connection, server_config, logger)
        self.is_log_raw = True

    def _create_switcher(self, buffer: bytes):
        from frontends.gamespy.protocols.query_report.v1.applications.switcher import (
            Switcher as V1Switcher,
        )
        from frontends.gamespy.protocols.query_report.v2.applications.switcher import (
            Switcher as V2Switcher,
        )

        assert isinstance(buffer, bytes)
        # !! qr v1 doesn't actually need encryption because encryption isn't part of the main communication process.
        if buffer[0] == ord("\\"):
            return V1Switcher(self, buffer.decode())
        else:
            return V2Switcher(self, buffer)

    # UDP has no persistent TCP-style client pool. Keep only verified heartbeats.
    _routes: OrderedDict[tuple, tuple[str, "Client", float]] = OrderedDict()

    def register_peer(self, key: str, shutdown: bool):
        route = (
            self.server_config.server_id,
            self.connection.remote_ip,
            self.connection.remote_port,
        )
        with self._lock:
            now = monotonic()
            while self._routes and next(iter(self._routes.values()))[2] <= now:
                self._routes.popitem(last=False)
            if shutdown:
                current = self._routes.get(route)
                if current and current[0] == key:
                    self._routes.pop(route)
                return
            self._routes[route] = (key, self, now + 180)
            self._routes.move_to_end(route)

    @staticmethod
    def websocket_message_callback(message: str) -> None:
        from secrets import randbits

        from core.contracts.query_report.v2.enums import CommndName

        from ..v2.contracts.responses import ClientMessageResponse
        from ..v2.contracts.results import ClientMessageResult

        event = ForwardedMessage.model_validate_json(message)
        with Client._lock:
            peer = Client._routes.get(
                (event.target_server_id, event.target_ip, event.target_port)
            )
        if not peer or peer[0] != event.registration or peer[2] <= monotonic():
            return
        key, client, _ = peer
        result = ClientMessageResult(
            command_name=CommndName.CLIENT_MESSAGE,
            instant_key=key,
            message_key=randbits(32),
            natneg_message=event.message,
        )
        client.send(ClientMessageResponse(result))
