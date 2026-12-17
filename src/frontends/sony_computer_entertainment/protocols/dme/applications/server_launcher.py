from frontends.deployments.launcher import Service as ListenerService
from frontends.deployments.launcher import TcpService, UdpService, launch
from frontends.library.transport.peers import Peers

from .client import Client


class Service(ListenerService):
    protocol_client = Client
    listeners = ("DME",)

    def __init__(
        self, routing: Peers | None = None, binding: str | None = None
    ) -> None:
        super().__init__(
            config_name="DME",
            client_cls=Client,
            network_server_cls=TcpService,
            routing=routing,
            binding=binding,
        )


class DMEUDPService(ListenerService):
    protocol_client = Client
    listeners = ("DMEUDP",)

    def __init__(
        self, routing: Peers | None = None, binding: str | None = None
    ) -> None:
        super().__init__(
            config_name="DMEUDP",
            client_cls=Client,
            network_server_cls=UdpService,
            routing=routing,
            binding=binding,
        )


class DMENatService(ListenerService):
    protocol_client = Client
    listeners = ("DMENat",)

    def __init__(
        self, routing: Peers | None = None, binding: str | None = None
    ) -> None:
        super().__init__(
            config_name="DMENat",
            client_cls=Client,
            network_server_cls=UdpService,
            routing=routing,
            binding=binding,
        )


if __name__ == "__main__":
    launch(["DME", "DMEUDP", "DMENat"])
