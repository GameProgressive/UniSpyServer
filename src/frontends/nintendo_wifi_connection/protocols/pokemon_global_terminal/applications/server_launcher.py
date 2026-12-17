from contextlib import ExitStack
from frontends.library.abstractions.server_launcher import ServicesFactory
from frontends.library.extentions.debug_helper import DebugHelper
from frontends.nintendo_wifi_connection.listener import ServiceBase
from frontends.nintendo_wifi_connection.listener import TerminalService

from .client import Client


class Service(ServiceBase):
    def __init__(self) -> None:
        super().__init__(
            config_name="PokemonGlobalTerminalGen4",
            client_cls=Client,
            network_server_cls=TerminalService,
        )


class PokemonGlobalTerminalGen5Service(ServiceBase):
    def __init__(self) -> None:
        super().__init__(
            config_name="PokemonGlobalTerminalGen5",
            client_cls=Client,
            network_server_cls=TerminalService,
        )


def services() -> list[ServiceBase]:
    with ExitStack() as cleanup:
        listeners: list[ServiceBase] = []
        listeners.append(Service())
        cleanup.callback(listeners[-1].stop)
        listeners.append(PokemonGlobalTerminalGen5Service())
        cleanup.callback(listeners[-1].stop)
        cleanup.pop_all()
        return listeners


if __name__ == "__main__":
    helper = DebugHelper("./frontends/", ServicesFactory(services()))
    helper.start()
