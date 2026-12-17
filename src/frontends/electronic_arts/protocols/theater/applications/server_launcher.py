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
    listeners = ("Theater",)

    def __init__(self, routing: Peers | None = None) -> None:
        super().__init__(
            config_name="Theater",
            client_cls=Client,
            network_server_cls=TcpService,
            routing=routing,
        )


class TheaterServerService(ListenerService):
    protocol_client = Client
    listeners = ("TheaterServer",)

    def __init__(self, routing: Peers | None = None) -> None:
        super().__init__(
            config_name="TheaterServer",
            client_cls=Client,
            network_server_cls=TcpService,
            routing=routing,
        )


class TheaterUDPService(ListenerService):
    protocol_client = Client
    listeners = ("TheaterUDP",)

    def __init__(self, routing: Peers | None = None) -> None:
        super().__init__(
            config_name="TheaterUDP",
            client_cls=Client,
            network_server_cls=UdpService,
            routing=routing,
        )


class TheaterServerUDPService(ListenerService):
    protocol_client = Client
    listeners = ("TheaterServerUDP",)

    def __init__(self, routing: Peers | None = None) -> None:
        super().__init__(
            config_name="TheaterServerUDP",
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
        listeners.append(TheaterServerService(routing=routing))
        cleanup.callback(listeners[-1].stop)
        listeners.append(TheaterUDPService(routing=routing))
        cleanup.callback(listeners[-1].stop)
        listeners.append(TheaterServerUDPService(routing=routing))
        cleanup.callback(listeners[-1].stop)
        cleanup.pop_all()
        return listeners


if __name__ == "__main__":
    helper = DebugHelper("./frontends/", ServicesFactory(services()))
    helper.start()
