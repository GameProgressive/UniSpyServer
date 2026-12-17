from frontends.deployments.launcher import Service as ListenerService
from frontends.deployments.launcher import TcpService, launch
from frontends.library.network.http_handler import HttpService
from frontends.library.transport.peers import Peers

from .client import Client


class Service(ListenerService):
    protocol_client = Client
    listeners = ("MUIS",)

    def __init__(
        self, routing: Peers | None = None, binding: str | None = None
    ) -> None:
        super().__init__(
            config_name="MUIS",
            client_cls=Client,
            network_server_cls=TcpService,
            routing=routing,
            binding=binding,
        )


class MUISApiService(ListenerService):
    protocol_client = Client
    listeners = ("MUISApi",)

    def __init__(
        self, routing: Peers | None = None, binding: str | None = None
    ) -> None:
        super().__init__(
            config_name="MUISApi",
            client_cls=Client,
            network_server_cls=HttpService,
            routing=routing,
            binding=binding,
        )


if __name__ == "__main__":
    launch(["MUIS", "MUISApi"])
