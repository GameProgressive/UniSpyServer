from types import MappingProxyType

from core.log_manager import LogManager
from frontends.library.abstractions.server_launcher import VERSION as VERSION
from frontends.library.abstractions.server_launcher import ServiceBase as BaseService
from frontends.library.abstractions.server_launcher import (
    ServicesFactory as ServicesFactory,
)

_SERVER_FULL_SHORT_NAME_MAPPING = MappingProxyType(
    {
        "PresenceConnectionManager": "PCM",
        "PresenceSearchPlayer": "PSP",
        "GCDKey": "GCDKey",
        "ServerBrowserV1": "SBv1",
        "ServerBrowserV2": "SBv2",
        "QueryReport": "QR",
        "NatNegotiation": "NN",
        "GameStatus": "GS",
        "Chat": "Chat",
        "WebServices": "Web",
        "GameTrafficRelay": "GTR",
    }
)


class ServiceBase(BaseService):
    """Keep historical logger names and GameSpy websocket paths."""

    def _create_logger(self) -> None:
        self._logger = LogManager.create(
            _SERVER_FULL_SHORT_NAME_MAPPING[self.config.server_name]
        )

    def _websocket_path(self) -> str:
        return f"/GameSpy/{self.config.server_name}/ws"
