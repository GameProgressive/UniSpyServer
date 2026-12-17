from frontends.deployments.launcher import Service as ListenerService
from frontends.deployments.launcher import TcpService, UdpService, launch
from frontends.library.transport.peers import Peers

from .client import Client


class Service(ListenerService):
    protocol_client = Client
    listeners = ("Theater",)

    def __init__(
        self, routing: Peers | None = None, binding: str | None = None
    ) -> None:
        super().__init__(
            config_name="Theater",
            client_cls=Client,
            network_server_cls=TcpService,
            routing=routing,
            binding=binding,
        )


class TheaterServerService(ListenerService):
    protocol_client = Client
    listeners = ("TheaterServer",)

    def __init__(
        self, routing: Peers | None = None, binding: str | None = None
    ) -> None:
        super().__init__(
            config_name="TheaterServer",
            client_cls=Client,
            network_server_cls=TcpService,
            routing=routing,
            binding=binding,
        )


class TheaterUDPService(ListenerService):
    protocol_client = Client
    listeners = ("TheaterUDP",)

    def __init__(
        self, routing: Peers | None = None, binding: str | None = None
    ) -> None:
        super().__init__(
            config_name="TheaterUDP",
            client_cls=Client,
            network_server_cls=UdpService,
            routing=routing,
            binding=binding,
        )


class TheaterServerUDPService(ListenerService):
    protocol_client = Client
    listeners = ("TheaterServerUDP",)

    def __init__(
        self, routing: Peers | None = None, binding: str | None = None
    ) -> None:
        super().__init__(
            config_name="TheaterServerUDP",
            client_cls=Client,
            network_server_cls=UdpService,
            routing=routing,
            binding=binding,
        )


if __name__ == "__main__":
    launch(["Theater", "TheaterServer", "TheaterUDP", "TheaterServerUDP"])
