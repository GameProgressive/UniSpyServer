from contextlib import ExitStack
from frontends.library.abstractions.server_launcher import ServicesFactory
from frontends.library.extentions.debug_helper import DebugHelper
from frontends.library.network.listener import ServiceBase
from frontends.library.network.listener import TcpService, UdpService
from frontends.library.transport.peers import Peers

from .client import Client


class Service(ServiceBase):
    def __init__(self, routing: Peers | None = None) -> None:
        super().__init__(
            config_name="Theater",
            client_cls=Client,
            network_server_cls=TcpService,
            routing=routing,
        )


class TheaterServerService(ServiceBase):
    def __init__(self, routing: Peers | None = None) -> None:
        super().__init__(
            config_name="TheaterServer",
            client_cls=Client,
            network_server_cls=TcpService,
            routing=routing,
        )


class TheaterUDPService(ServiceBase):
    def __init__(self, routing: Peers | None = None) -> None:
        super().__init__(
            config_name="TheaterUDP",
            client_cls=Client,
            network_server_cls=UdpService,
            routing=routing,
        )


class TheaterServerUDPService(ServiceBase):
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
