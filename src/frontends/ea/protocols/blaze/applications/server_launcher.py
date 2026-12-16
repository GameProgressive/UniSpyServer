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
        return TlsAcceptor(TlsConfig.from_files("BLAZE_REDIRECTOR", allow_legacy=True))


if __name__ == "__main__":
    launch(Service)
