"""Select DWC services by registry name, allowing standalone and combined launches."""

from contextlib import ExitStack

from core.contracts.nintendo_wifi_connection.services import ServiceName
from core.settings import runtime_options
from frontends.library.abstractions.client import ClientBase
from frontends.library.abstractions.connections import NetworkServiceBase, WorkerMixin
from frontends.library.abstractions.server_launcher import ServiceBase, ServicesFactory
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


def selected(standalone: bool = False) -> list[ServiceName]:
    names = runtime_options.get("UNISPY_DWC_SERVICES")
    if names is None:
        return list(ServiceName) if standalone else []
    if names.strip().lower() == "all":
        return list(ServiceName)
    by_name = {name.lower(): name for name in ServiceName}
    result: list[ServiceName] = []
    for key in names.lower().split(","):
        if key := key.strip():
            if key not in by_name or by_name[key] in result:
                raise ValueError(f"Invalid or duplicate DWC service {key}")
            result.append(by_name[key])
    return result


class TerminalService(TcpService):
    handler_cls = TerminalHandler


class Service(ServiceBase):
    protocol_client: type[ClientBase]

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


def services(standalone: bool = False) -> list[Service]:
    return build(selected(standalone), standalone)


def launch(names: list[str]):
    ServicesFactory(build([ServiceName(name) for name in names], True)).start()


def build(names, standalone):
    from .registry import service_type

    if not names and standalone:
        raise ValueError("No DWC services selected")
    with ExitStack() as cleanup:
        result = []
        for name in names:
            listener = service_type(name)()
            cleanup.callback(listener.stop)
            result.append(listener)
        cleanup.pop_all()
        return result


if __name__ == "__main__":
    ServicesFactory(services(standalone=True)).start()
