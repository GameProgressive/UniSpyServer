from frontends.library.abstractions.server_launcher import ServicesFactory
from frontends.library.extentions.debug_helper import DebugHelper
from core.contracts.listeners import Endpoint
from frontends.library.network.listener import Service as ListenerService
from frontends.library.network.listener import TcpService
from frontends.library.network.tls.acceptor import TlsAcceptor
from frontends.library.network.tls.config import TlsConfig
from frontends.library.transport.peers import Peers

from .client import Client


class Service(ListenerService):
    protocol_client = Client
    listeners = ("BlazeRedirector",)

    def __init__(self, routing: Peers | None = None) -> None:
        super().__init__(
            config_name="BlazeRedirector",
            client_cls=Client,
            network_server_cls=TcpService,
            routing=routing,
        )

    @staticmethod
    def tls_for(spec: Endpoint) -> TlsAcceptor | None:
        return TlsAcceptor(TlsConfig.shared("BLAZE_REDIRECTOR", allow_legacy=True))


if __name__ == "__main__":
    service = Service()
    helper = DebugHelper("./frontends/", ServicesFactory([service]))
    helper.start()
