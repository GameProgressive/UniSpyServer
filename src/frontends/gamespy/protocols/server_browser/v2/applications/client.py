from collections.abc import Callable
from threading import RLock
from typing import TYPE_CHECKING

from frontends.gamespy.library.abstractions.client import ClientBase, ClientInfoBase
from frontends.gamespy.library.abstractions.connections import ConnectionBase
from frontends.gamespy.library.abstractions.contracts import ResponseBase
from frontends.gamespy.library.configs import ServerConfig
from frontends.gamespy.library.log.log_manager import LogWriter

from ..aggregates.encryption import (
    EnctypeX,
)
from ..aggregates.enums import (
    ServerListUpdateOption,
)

if TYPE_CHECKING:
    from frontends.gamespy.library.abstractions.switcher import SwitcherBase


class ClientInfo(ClientInfoBase):
    game_secret_key: str
    client_challenge: str
    search_type: ServerListUpdateOption
    game_name: str


class Client(ClientBase):
    is_log_raw: bool
    info: ClientInfo
    crypto: EnctypeX | None

    def __init__(
        self, connection: ConnectionBase, server_config: ServerConfig, logger: LogWriter
    ):
        super().__init__(connection, server_config, logger)
        self.is_log_raw = True
        self.info = ClientInfo()
        self.output_lock = RLock()
        self.refresh: Callable[[], None] | None = None
        self.closed = False

    def on_received(self, buffer: bytes) -> None:
        # EnctypeX applies only to the master-to-browser stream.
        self.dispatch_frame(buffer)

    def send(self, response: ResponseBase) -> None:
        with self.output_lock:
            if not self.closed:
                super().send(response)

    def on_disconnected(self) -> None:
        with self.output_lock:
            self.closed = True
            self.refresh = None
            self.crypto = None
        super().on_disconnected()

    def _create_switcher(self, buffer: bytes) -> "SwitcherBase":
        from .switcher import (
            Switcher,
        )

        return Switcher(self, buffer)
