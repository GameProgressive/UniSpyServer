from frontends.library.abstractions.server_launcher import ServicesFactory
from frontends.library.extentions.debug_helper import DebugHelper
from frontends.nintendo_wifi_connection.listener import (
    Service as ListenerService,
)
from frontends.library.network.http_handler import HttpService

from .client import Client


class Service(ListenerService):
    protocol_client = Client
    listeners = ("PokemonValidation",)

    def __init__(self) -> None:
        super().__init__(
            config_name="PokemonValidation",
            client_cls=Client,
            network_server_cls=HttpService,
        )


if __name__ == "__main__":
    service = Service()
    helper = DebugHelper("./frontends/", ServicesFactory([service]))
    helper.start()
