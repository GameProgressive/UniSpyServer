from pydantic import TypeAdapter

from core.contracts.listeners import Endpoint
from core.settings import runtime_options
from frontends.deployments.launcher import Service as ListenerService
from frontends.deployments.launcher import TcpService, launch
from frontends.library.network.tls.acceptor import TlsAcceptor
from frontends.library.network.tls.config import TlsConfig
from frontends.library.transport.peers import Peers

from .client import Client


class FeslService(ListenerService):
    @staticmethod
    def tls_for(spec: Endpoint) -> TlsAcceptor | None:
        if not TypeAdapter(bool).validate_python(
            runtime_options.get("UNISPY_FESL_TLS", "off")
        ):
            return None
        return TlsAcceptor(TlsConfig.shared("FESL", allow_legacy=True))


class Service(FeslService):
    protocol_client = Client
    listeners = ("FESL",)

    def __init__(
        self, routing: Peers | None = None, binding: str | None = None
    ) -> None:
        super().__init__(
            config_name="FESL",
            client_cls=Client,
            network_server_cls=TcpService,
            routing=routing,
            binding=binding,
        )


class FESLServerService(FeslService):
    protocol_client = Client
    listeners = ("FESLServer",)

    def __init__(
        self, routing: Peers | None = None, binding: str | None = None
    ) -> None:
        super().__init__(
            config_name="FESLServer",
            client_cls=Client,
            network_server_cls=TcpService,
            routing=routing,
            binding=binding,
        )


if __name__ == "__main__":
    launch(["FESL", "FESLServer"])
