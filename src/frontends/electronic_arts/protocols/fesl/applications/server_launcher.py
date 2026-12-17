from contextlib import ExitStack

from pydantic import TypeAdapter

from core.contracts.listeners import Endpoint
from core.settings import runtime_options
from frontends.library.abstractions.server_launcher import ServicesFactory
from frontends.library.extentions.debug_helper import DebugHelper
from frontends.library.network.listener import ServiceBase, SSLService, TcpService
from frontends.library.network.tls.acceptor import TlsAcceptor
from frontends.library.network.tls.config import TlsConfig
from frontends.library.transport.peers import Peers

from .client import Client


def tls_enabled() -> bool:
    return TypeAdapter(bool).validate_python(
        runtime_options.get("UNISPY_FESL_TLS", "off")
    )


class FeslService(ServiceBase):
    @staticmethod
    def tls_for(spec: Endpoint) -> TlsAcceptor | None:
        if not tls_enabled():
            return None
        return TlsAcceptor(TlsConfig.shared("FESL", allow_legacy=True))


class Service(FeslService):
    def __init__(self, routing: Peers | None = None) -> None:
        super().__init__(
            config_name="FESL",
            client_cls=Client,
            network_server_cls=SSLService if tls_enabled() else TcpService,
            routing=routing,
        )


class FESLServerService(FeslService):
    def __init__(self, routing: Peers | None = None) -> None:
        super().__init__(
            config_name="FESLServer",
            client_cls=Client,
            network_server_cls=SSLService if tls_enabled() else TcpService,
            routing=routing,
        )


def services() -> list[ServiceBase]:
    with ExitStack() as cleanup:
        routing = Peers()
        listeners: list[ServiceBase] = []
        listeners.append(Service(routing=routing))
        cleanup.callback(listeners[-1].stop)
        listeners.append(FESLServerService(routing=routing))
        cleanup.callback(listeners[-1].stop)
        cleanup.pop_all()
        return listeners


if __name__ == "__main__":
    helper = DebugHelper("./frontends/", ServicesFactory(services()))
    helper.start()
