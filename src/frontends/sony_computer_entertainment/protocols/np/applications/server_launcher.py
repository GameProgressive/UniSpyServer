from contextlib import ExitStack
from frontends.library.abstractions.server_launcher import ServiceBase
from frontends.library.abstractions.server_launcher import ServicesFactory
from frontends.library.extentions.debug_helper import DebugHelper
from core.contracts.listeners import Endpoint
from frontends.library.network.listener import Service as ListenerService
from frontends.library.network.listener import TcpService, UdpService
from frontends.library.network.tls.acceptor import TlsAcceptor
from frontends.library.network.tls.config import TlsConfig
from frontends.library.transport.peers import Peers

from .client import Client


class Service(ListenerService):
    protocol_client = Client
    listeners = ("NP",)

    def __init__(self, routing: Peers | None = None) -> None:
        super().__init__(
            config_name="NP",
            client_cls=Client,
            network_server_cls=TcpService,
            routing=routing,
        )

    @staticmethod
    def tls_for(spec: Endpoint) -> TlsAcceptor | None:
        if spec.transport != "np":
            return None
        return TlsAcceptor(TlsConfig.shared("NP"))


class NPUDPService(ListenerService):
    protocol_client = Client
    listeners = ("NPUDP",)

    def __init__(self, routing: Peers | None = None) -> None:
        super().__init__(
            config_name="NPUDP",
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
        listeners.append(NPUDPService(routing=routing))
        cleanup.callback(listeners[-1].stop)
        cleanup.pop_all()
        return listeners


if __name__ == "__main__":
    helper = DebugHelper("./frontends/", ServicesFactory(services()))
    helper.start()
