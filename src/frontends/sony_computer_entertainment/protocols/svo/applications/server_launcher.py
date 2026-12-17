from frontends.deployments.launcher import Service as ListenerService
from frontends.deployments.launcher import launch
from frontends.library.network.http_handler import HttpService
from frontends.library.transport.peers import Peers

from .client import Client


class Service(ListenerService):
    protocol_client = Client
    listeners = ("SVO",)

    def __init__(
        self, routing: Peers | None = None, binding: str | None = None
    ) -> None:
        super().__init__(
            config_name="SVO",
            client_cls=Client,
            network_server_cls=HttpService,
            routing=routing,
            binding=binding,
        )


class SVOExtraService(ListenerService):
    protocol_client = Client
    listeners = ("SVOExtra",)

    def __init__(
        self, routing: Peers | None = None, binding: str | None = None
    ) -> None:
        super().__init__(
            config_name="SVOExtra",
            client_cls=Client,
            network_server_cls=HttpService,
            routing=routing,
            binding=binding,
        )


if __name__ == "__main__":
    launch(["SVO", "SVOExtra"])
