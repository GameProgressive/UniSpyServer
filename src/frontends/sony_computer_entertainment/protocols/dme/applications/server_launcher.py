from contextlib import ExitStack
from frontends.library.abstractions.server_launcher import ServiceBase
from frontends.library.abstractions.server_launcher import ServicesFactory
from frontends.library.extentions.debug_helper import DebugHelper
from frontends.library.network.listener import Service as ListenerService
from frontends.library.network.listener import TcpService, UdpService
from frontends.library.transport.peers import Peers

from .client import Client


class Service(ListenerService):
    protocol_client = Client
    listeners = ("DME",)

    def __init__(self, routing: Peers | None = None) -> None:
        super().__init__(
            config_name="DME",
            client_cls=Client,
            network_server_cls=TcpService,
            routing=routing,
        )


class DMEUDPService(ListenerService):
    protocol_client = Client
    listeners = ("DMEUDP",)

    def __init__(self, routing: Peers | None = None) -> None:
        super().__init__(
            config_name="DMEUDP",
            client_cls=Client,
            network_server_cls=UdpService,
            routing=routing,
        )


class DMENatService(ListenerService):
    protocol_client = Client
    listeners = ("DMENat",)

    def __init__(self, routing: Peers | None = None) -> None:
        super().__init__(
            config_name="DMENat",
            client_cls=Client,
            network_server_cls=UdpService,
            routing=routing,
        )


def services() -> list[ServiceBase]:
    with ExitStack() as cleanup:
        routing = Peers()
        listeners: list[ServiceBase] = []
        listeners.append(Service(routing=routing))
        cleanup.callback(listeners[-1].stop)
        listeners.append(DMEUDPService(routing=routing))
        cleanup.callback(listeners[-1].stop)
        listeners.append(DMENatService(routing=routing))
        cleanup.callback(listeners[-1].stop)
        cleanup.pop_all()
        return listeners


if __name__ == "__main__":
    helper = DebugHelper("./frontends/", ServicesFactory(services()))
    helper.start()
