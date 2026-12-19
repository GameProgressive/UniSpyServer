from core.settings import runtime_options
from frontends.library.abstractions.client import ClientBase
from frontends.library.abstractions.connections import NetworkServiceBase, WorkerMixin
from frontends.library.abstractions.server_launcher import ServiceBase as BaseService
from frontends.library.network.http_wire import RateLimit
from frontends.library.network.parameters import ListenerParams
from frontends.library.network.tcp_handler import TcpService
from frontends.library.transport.peers import Peers

from .transport import TerminalHandler

RATE_PREFIXES = {
    "NAS": "NAS",
    "GameStats2": "DWC_GAMESTATS2",
    "DLS1": "DLS1",
    "WiiConnect24": "WIICONNECT24",
    "WAPP": "WAPP",
    "MKWRace": "MKW_RACE",
    "PokemonGTS": "PKMN_GTS",
    "PokemonPlaza": "PKMN_PLAZA",
    "PokemonValidation": "PKMN_VLDT",
    "PokemonGameSync": "PKMN_GAMESYNC",
    "PokemonGlobalTerminalGen4": "PKMN_GLOBAL_TERMINAL_GEN4",
    "PokemonGlobalTerminalGen5": "PKMN_GLOBAL_TERMINAL_GEN5",
}


class TerminalService(TcpService):
    handler_cls = TerminalHandler


class ServiceBase(BaseService):
    def __init__(
        self,
        config_name: str,
        client_cls: type[ClientBase],
        network_server_cls: type[NetworkServiceBase],
    ):
        super().__init__(
            config_name=config_name,
            client_cls=client_cls,
            network_server_cls=network_server_cls,
        )
        if self.shared_params is not None:
            return
        server = self._network_server._server
        assert isinstance(server, WorkerMixin)
        server.idle_timeout = 30

    def _server_params(self) -> ListenerParams:
        prefix = RATE_PREFIXES[self.config.server_name]
        rate = RateLimit(
            int(
                runtime_options.get(
                    f"UNISPY_{prefix}_MAX_REQUESTS_PER_SEC_PER_IP", "120"
                )
            )
        )
        return ListenerParams(
            self.config, self._client_cls, self._logger, rate, Peers(), None
        )
