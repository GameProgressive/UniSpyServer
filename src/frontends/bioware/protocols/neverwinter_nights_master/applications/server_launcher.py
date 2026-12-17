from frontends.library.abstractions.server_launcher import ServicesFactory
from frontends.library.extentions.debug_helper import DebugHelper
from frontends.library.network.listener import Service as ListenerService
from frontends.library.network.listener import UdpService
from frontends.library.transport.peers import Peers

from .client import Client


class Service(ListenerService):
    protocol_client = Client
    listeners = ("NWMaster",)

    def __init__(self, routing: Peers | None = None) -> None:
        super().__init__(
            config_name="NWMaster",
            client_cls=Client,
            network_server_cls=UdpService,
            routing=routing,
        )


if __name__ == "__main__":
    service = Service()
    helper = DebugHelper("./frontends/", ServicesFactory([service]))
    helper.start()
