from types import MappingProxyType

from frontends.library.abstractions.server_launcher import VERSION as VERSION
from frontends.library.abstractions.server_launcher import ServiceBase as BaseService
from frontends.library.abstractions.server_launcher import (
    ServicesFactory as ServicesFactory,
)

_SERVER_FULL_SHORT_NAME_MAPPING = MappingProxyType(
    {
        "PresenceConnectionManager": "PCM",
        "PresenceSearchPlayer": "PSP",
        "CDKey": "CDKey",
        "ServerBrowserV1": "SBv1",
        "ServerBrowserV2": "SBv2",
        "QueryReport": "QR",
        "NatNegotiation": "NN",
        "GameStatus": "GS",
        "Chat": "Chat",
        "WebServices": "Web",
    }
)


class ServiceBase(BaseService):
    """Keep historical logger names and GameSpy websocket paths."""

    @property
    def logger_name(self) -> str:
        short = _SERVER_FULL_SHORT_NAME_MAPPING.get(self.config.server_name)
        return f"gs.{short.lower()}" if short else super().logger_name

    def _websocket_path(self) -> str:
        return f"/GameSpy/{self.config.server_name}/ws"
