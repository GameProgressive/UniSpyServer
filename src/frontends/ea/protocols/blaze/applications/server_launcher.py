from core.contracts.listeners import Endpoint
from frontends.deployments.launcher import Service as ListenerService
from frontends.deployments.launcher import TcpService, launch
from frontends.library.network.tls.acceptor import TlsAcceptor
from frontends.library.network.tls.config import TlsConfig
from frontends.library.transport.peers import Peers

from .client import Client


class Service(ListenerService):
    protocol_client = Client
    listeners = ("BlazeRedirector",)

    def __init__(
        self, routing: Peers | None = None, binding: str | None = None
    ) -> None:
        super().__init__(
            config_name="BlazeRedirector",
            client_cls=Client,
            network_server_cls=TcpService,
            routing=routing,
            binding=binding,
        )

    @staticmethod
    def tls_for(spec: Endpoint) -> TlsAcceptor | None:
        return TlsAcceptor(TlsConfig.shared("BLAZE_REDIRECTOR", allow_legacy=True))


if __name__ == "__main__":
    launch(["BlazeRedirector"])
