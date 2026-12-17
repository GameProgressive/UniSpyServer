from frontends.library.abstractions.server_launcher import ServicesFactory
from frontends.library.extentions.debug_helper import DebugHelper
from frontends.library.network.listener import Service as ListenerService
from frontends.library.network.http_handler import HttpService
from frontends.library.transport.peers import Peers

from .client import Client


class Service(ListenerService):
    protocol_client = Client
    listeners = ("Direct2Game",)

    def __init__(self, routing: Peers | None = None) -> None:
        super().__init__(
            config_name="Direct2Game",
            client_cls=Client,
            network_server_cls=HttpService,
            routing=routing,
        )


if __name__ == "__main__":
    service = Service()
    helper = DebugHelper("./frontends/", ServicesFactory([service]))
    helper.start()
