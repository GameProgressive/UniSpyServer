from frontends.deployments.launcher import Service as ListenerService
from frontends.deployments.launcher import TcpService, launch
from frontends.library.transport.peers import Peers

from .client import Client


class Service(ListenerService):
    protocol_client = Client
    listeners = ("MLS",)

    def __init__(
        self, routing: Peers | None = None, binding: str | None = None
    ) -> None:
        super().__init__(
            config_name="MLS",
            client_cls=Client,
            network_server_cls=TcpService,
            routing=routing,
            binding=binding,
        )


if __name__ == "__main__":
    launch(["MLS"])
