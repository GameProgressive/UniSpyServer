from frontends.deployments.launcher import Service as ListenerService
from frontends.deployments.launcher import UdpService, launch
from frontends.library.transport.peers import Peers

from .client import Client


class Service(ListenerService):
    protocol_client = Client
    listeners = ("NWMaster",)

    def __init__(
        self, routing: Peers | None = None, binding: str | None = None
    ) -> None:
        super().__init__(
            config_name="NWMaster",
            client_cls=Client,
            network_server_cls=UdpService,
            routing=routing,
            binding=binding,
        )


if __name__ == "__main__":
    launch(["NWMaster"])
