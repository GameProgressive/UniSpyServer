from core.settings import runtime_options

from pydantic import TypeAdapter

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
        if not TypeAdapter(bool).validate_python(
            runtime_options.get("UNISPY_FESL_TLS", "off")
        ):
            return None
        return TlsAcceptor(TlsConfig.from_files("FESL", allow_legacy=True))


if __name__ == "__main__":
    launch(Service)
