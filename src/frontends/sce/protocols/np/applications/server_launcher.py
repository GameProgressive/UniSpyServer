from core.settings import runtime_options

from core.contracts.listeners import Endpoint
from frontends.deployments.launcher import Service as ListenerService
from frontends.deployments.launcher import launch
from frontends.library.network.tls.acceptor import TlsAcceptor
from frontends.library.network.tls.config import TlsConfig

from ..aggregates.enums import Listener
from .client import Client


class Service(ListenerService):
    protocol_client = Client
    listeners = tuple(Listener)

    @staticmethod
    def tls_for(spec: Endpoint) -> TlsAcceptor | None:
        if spec.transport != "np":
            return None
        cert = runtime_options.get("UNISPY_NP_TLS_CERT")
        key = runtime_options.get("UNISPY_NP_TLS_KEY")
        if not cert or not key:
            raise ValueError("TLS certificate and key required for NP")
        return TlsAcceptor(TlsConfig.model_validate({"default_identity": (cert, key)}))


if __name__ == "__main__":
    launch(Service)
