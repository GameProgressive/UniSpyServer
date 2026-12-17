from contextlib import ExitStack
from frontends.library.abstractions.server_launcher import ServiceBase
from frontends.library.abstractions.server_launcher import ServicesFactory
from frontends.library.extentions.debug_helper import DebugHelper
from frontends.library.network.listener import Service as ListenerService
from frontends.library.network.listener import TcpService
from frontends.library.network.http_handler import HttpService
from frontends.library.transport.peers import Peers

from .client import Client


class Service(ListenerService):
    protocol_client = Client
    listeners = ("CNCOnline",)

    def __init__(self, routing: Peers | None = None) -> None:
        super().__init__(
            config_name="CNCOnline",
            client_cls=Client,
            network_server_cls=HttpService,
            routing=routing,
        )


class CNCLadderService(ListenerService):
    requests_per_second = 20
    protocol_client = Client
    listeners = ("CNCLadder",)

    def __init__(self, routing: Peers | None = None) -> None:
        super().__init__(
            config_name="CNCLadder",
            client_cls=Client,
            network_server_cls=TcpService,
            routing=routing,
        )


def services() -> list[ServiceBase]:
    with ExitStack() as cleanup:
        routing = Peers()
        listeners: list[ServiceBase] = []
        listeners.append(Service(routing=routing))
        cleanup.callback(listeners[-1].stop)
        listeners.append(CNCLadderService(routing=routing))
        cleanup.callback(listeners[-1].stop)
        cleanup.pop_all()
        return listeners


if __name__ == "__main__":
    helper = DebugHelper("./frontends/", ServicesFactory(services()))
    helper.start()
