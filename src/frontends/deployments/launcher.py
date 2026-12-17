"""Opt-in launchers built on the existing frontend registry and bounded workers."""

from contextlib import ExitStack
from ipaddress import ip_address

from core.configs import CONFIG
from core.contracts.listeners import ENDPOINTS, GROUPS, Endpoint
from core.settings import runtime_options
from frontends.library.abstractions.connections import (
    NetworkServiceBase,
    ServerParams,
    WorkerMixin,
)
from frontends.library.abstractions.server_launcher import ServiceBase, ServicesFactory
from frontends.library.network.http_wire import RateLimit
from frontends.library.network.parameters import ListenerParams
from frontends.library.network.stream import Connection, Datagram, Peers
from frontends.library.network.tcp_handler import TcpService as BaseTcpService
from frontends.library.network.tls.acceptor import TlsAcceptor
from frontends.library.network.udp_handler import FullDatagramServer
from frontends.library.network.udp_handler import UdpService as BaseUdpService
from frontends.library.transport.gateway import GatewayClient

_BUNDLES = {
    "fesl": ["FESL", "FESLServer"],
    "theater": ["Theater", "TheaterServer", "TheaterUDP", "TheaterServerUDP"],
    "dme": ["DME", "DMEUDP", "DMENat"],
    "np": ["NP", "NPUDP"],
    "muis": ["MUIS", "MUISApi"],
    "svo": ["SVO", "SVOExtra"],
}


def selected(group: str, standalone: bool = False) -> list[str]:
    choices = {
        k.lower(): k for k, spec in ENDPOINTS.items() if spec.family in GROUPS[group]
    }
    names = runtime_options.get(f"UNISPY_{group.upper()}_SERVICES")
    if names is None:
        if not standalone:
            return []
        names = "all"
    if names.strip().lower() == "all":
        return list(choices.values())
    result = []
    for key in names.lower().split(","):
        if not (key := key.strip()):
            continue
        if key not in choices:
            raise ValueError(f"Unknown {group} listener {key}")
        for name in _BUNDLES.get(key, [choices[key]]):
            if name not in result:
                result.append(name)
    return result


def bindings(name: str) -> list[str]:
    """Extra entries with the same server_name represent additional sockets."""
    if name not in CONFIG.servers:
        raise ValueError(f"Missing listener {name}")
    keys = [name] + [
        key
        for key, config in CONFIG.servers.items()
        if key != name and config.server_name == name
    ]
    addresses = set()
    for key in keys:
        config = CONFIG.servers[key]
        host = ip_address(config.listening_address)
        port = config.listening_port
        if (host, port) in addresses:
            raise ValueError(f"Duplicate binds for {name}")
        addresses.add((host, port))
    return keys


class TcpService(BaseTcpService):
    handler_cls = Connection


class UdpService(BaseUdpService):
    handler_cls = Datagram

    server_cls = FullDatagramServer

    def __init__(self, param: ServerParams):
        self.extra = ExitStack()
        super().__init__(param)

    def bind_peers(self, peers: Peers, spec: Endpoint):
        assert isinstance(self._server, FullDatagramServer)
        self.extra.callback(peers.bind(spec, self._server.socket))

    def stop(self):
        try:
            super().stop()
        finally:
            self.extra.close()


class Service(ServiceBase):
    protocol_client: type[GatewayClient]
    requests_per_second: int | None = None

    @staticmethod
    def tls_for(spec: Endpoint) -> TlsAcceptor | None:
        return None

    def __init__(
        self,
        config_name: str,
        client_cls: type[GatewayClient],
        network_server_cls: type[NetworkServiceBase],
        *,
        routing: Peers | None = None,
        binding: str | None = None,
    ):
        self.routing = routing if routing is not None else Peers()
        key = binding or config_name
        if CONFIG.servers[key].server_name != config_name:
            raise ValueError(f"Listener {key} must identify {config_name}")
        super().__init__(
            config_name=key,
            client_cls=client_cls,
            network_server_cls=network_server_cls,
        )
        server = self._network_server._server
        assert isinstance(server, WorkerMixin)
        server.idle_timeout = 30
        if isinstance(self._network_server, UdpService):
            try:
                self._network_server.bind_peers(self.routing, ENDPOINTS[config_name])
            except Exception:
                self._network_server.stop()
                raise

    def _server_params(self) -> ListenerParams:
        spec = ENDPOINTS[self.config.server_name]
        limit = self.requests_per_second or (1024 if spec.transport == "udp" else 120)
        return ListenerParams(
            self.config,
            self._client_cls,
            self._logger,
            RateLimit(limit),
            self.routing,
            self.tls_for(spec),
        )


def services(group: str, standalone: bool = False) -> list[Service]:
    chosen = selected(group, standalone)
    return build(chosen, group, standalone)


def launch(names: list[str]):
    ServicesFactory(build(names, "standalone", True)).start()


def build(chosen, group, standalone):
    from .registry import service_type

    if not chosen and standalone:
        raise ValueError(f"No {group} services selected")
    routing = Peers()
    result = []
    with ExitStack() as cleanup:
        for name in chosen:
            for binding in bindings(name):
                server = service_type(name)(routing=routing, binding=binding)
                cleanup.callback(server.stop)
                result.append(server)
        cleanup.pop_all()
    return result


def run(group: str) -> None:
    ServicesFactory(services(group, standalone=True)).start()
