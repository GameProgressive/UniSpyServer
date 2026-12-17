from frontends.nintendo_wifi_connection.server_launcher import (
    Service as ListenerService,
)
from frontends.nintendo_wifi_connection.server_launcher import TerminalService, launch

from .client import Client


class Service(ListenerService):
    protocol_client = Client
    listeners = ("PokemonGlobalTerminalGen4",)

    def __init__(self) -> None:
        super().__init__(
            config_name="PokemonGlobalTerminalGen4",
            client_cls=Client,
            network_server_cls=TerminalService,
        )


class PokemonGlobalTerminalGen5Service(ListenerService):
    protocol_client = Client
    listeners = ("PokemonGlobalTerminalGen5",)

    def __init__(self) -> None:
        super().__init__(
            config_name="PokemonGlobalTerminalGen5",
            client_cls=Client,
            network_server_cls=TerminalService,
        )


if __name__ == "__main__":
    launch(["PokemonGlobalTerminalGen4", "PokemonGlobalTerminalGen5"])
