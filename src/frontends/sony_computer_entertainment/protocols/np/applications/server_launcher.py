from core.contracts.listeners import Endpoint
from frontends.deployments.launcher import Service as ListenerService
from frontends.deployments.launcher import TcpService, UdpService, launch
from frontends.library.network.tls.acceptor import TlsAcceptor
from frontends.library.network.tls.config import TlsConfig
from frontends.library.transport.peers import Peers

from .client import Client


class Service(ListenerService):
    protocol_client = Client
    listeners = ("NP",)

    def __init__(
        self, routing: Peers | None = None, binding: str | None = None
    ) -> None:
        super().__init__(
            config_name="NP",
            client_cls=Client,
            network_server_cls=TcpService,
            routing=routing,
            binding=binding,
        )

    @staticmethod
    def tls_for(spec: Endpoint) -> TlsAcceptor | None:
        if spec.transport != "np":
            return None
        return TlsAcceptor(TlsConfig.shared("NP"))


class NPUDPService(ListenerService):
    protocol_client = Client
    listeners = ("NPUDP",)

    def __init__(
        self, routing: Peers | None = None, binding: str | None = None
    ) -> None:
        super().__init__(
            config_name="NPUDP",
            client_cls=Client,
            network_server_cls=UdpService,
            routing=routing,
            binding=binding,
        )


if __name__ == "__main__":
    launch(["NP", "NPUDP"])
