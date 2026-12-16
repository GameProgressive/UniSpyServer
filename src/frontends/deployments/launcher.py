"""Opt-in launchers built on the existing frontend registry and bounded workers."""

from core.settings import runtime_options
import socket
import socketserver
from contextlib import ExitStack
from ipaddress import ip_address
from uuid import NAMESPACE_URL, uuid5

from core.configs import CONFIG, ServerConfig
from core.contracts.listeners import ENDPOINTS, GROUPS, Endpoint, rpc_token
from frontends.library.abstractions.connections import ServerParams, WorkerMixin
from frontends.library.abstractions.server_launcher import ServiceBase, ServicesFactory
from frontends.library.network.http_handler import HttpService
from frontends.library.network.http_wire import RateLimit
from frontends.library.network.stream import Connection, Datagram, Peers
from frontends.library.network.tcp_handler import TcpService
from frontends.library.network.tls.acceptor import TlsAcceptor
from frontends.library.network.udp_handler import FullDatagramServer, UdpService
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
        configured = [name for name in choices.values() if name in CONFIG.servers]
        if configured or not standalone:
            return configured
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


def _bind(address: str) -> tuple[str, int]:
    host, _, port = address.strip().rpartition(":")
    if host.startswith("[") and host.endswith("]"):
        host = host[1:-1]
    elif ":" in host:
        raise ValueError("Enclose IPv6 in brackets")
    if not port.isascii() or not port.isdecimal() or int(port) > 65535:
        raise ValueError("Expected IP:port")
    return str(ip_address(host)), int(port)


def endpoints(name: str) -> list[ServerConfig]:
    spec = ENDPOINTS[name]
    key = "UNISPY_" + spec.env
    raw = runtime_options.get(key, "")
    if spec.module in ("fesl", "theater"):
        raw = runtime_options.get(key + "S") or raw
    entry = CONFIG.servers.get(name)
    if name == "CNCMangler" and raw == "hostname:4321":
        raw = socket.gethostbyname(socket.gethostname()) + ":4321"
    if raw:
        addresses = [_bind(addr) for addr in raw.split(",")]
    elif entry:
        addresses = [(str(ip_address(entry.listening_address)), entry.listening_port)]
    else:
        host = (
            "127.0.0.1"
            if spec.local
            else runtime_options.get("UNISPY_GATEWAY_BIND_IP", "0.0.0.0")
        )
        addresses = [(str(ip_address(host)), spec.port)]
    if name == "NWMaster" and (
        extra := runtime_options.get("UNISPY_NWMASTER_BIND_EXTRA")
    ):
        addresses.extend(_bind(x) for x in extra.split(","))
    if len(set(addresses)) != len(addresses):
        raise ValueError(f"Duplicate binds for {name}")
    if name == "CNCMangler" and any(
        ip_address(host).version != 4
        or ip_address(host).is_unspecified
        or ip_address(host).is_multicast
        or not 1 <= port <= 65532
        for host, port in addresses
    ):
        raise ValueError(
            "CNCMangler requires assigned IPv4 addresses and four available UDP ports"
        )
    return [
        ServerConfig(
            protocol=spec.family,
            server_name=name,
            listening_address=host,
            listening_port=port,
            server_id=entry.server_id
            if entry and len(addresses) == 1
            else uuid5(
                NAMESPACE_URL,
                f"unispy:{spec.family}:{name}:{socket.gethostname()}:{host}:{port}",
            ),
        )
        for host, port in addresses
    ]


class RelayPorts(UdpService):
    """Mangler replies must originate from the requested adjacent ports."""

    server_cls = FullDatagramServer

    def __init__(self, param: ServerParams):
        self.extra = ExitStack()
        super().__init__(param)

    def adjacent(self, peers: Peers, spec: Endpoint):
        config = self.unispy_param.config
        for offset in range(1, 4):
            sock = self.extra.enter_context(
                socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            )
            sock.bind((config.listening_address, config.listening_port + offset))
            self.extra.callback(peers.bind(spec, sock))

    def stop(self):
        try:
            super().stop()
        finally:
            self.extra.close()


class Service(ServiceBase):
    protocol_client: type[GatewayClient]

    @staticmethod
    def tls_for(spec: Endpoint) -> TlsAcceptor | None:
        return None

    def __init__(self, config: ServerConfig, routing: Peers):
        service = config.server_name
        spec = ENDPOINTS[service]
        limit = RateLimit(
            20
            if spec.transport == "ladder"
            else 200
            if spec.module == "mangler"
            else 1024
            if spec.transport == "udp"
            else 120
        )
        if spec.transport == "http":
            Http = type(
                "Http",
                (self.protocol_client,),
                {"limiter": limit, "codecs": routing.codecs},
            )

            acceptor = self.tls_for(spec)

            class HTTP(HttpService):
                tls = acceptor

            super().__init__(config, Http, HTTP)
        elif spec.transport == "udp":

            class Packet(Datagram):
                name = service
                peers = routing
                rate = limit

            class UDP(RelayPorts):
                handler_cls = Packet

            super().__init__(config, self.protocol_client, UDP)
        else:
            acceptor = self.tls_for(spec)

            class SocketHandler(Connection):
                name = service
                peers = routing
                rate = limit
                tls = acceptor

            class TCP(TcpService):
                handler_cls = SocketHandler

            super().__init__(config, self.protocol_client, TCP)
        server = self._network_server._server
        assert isinstance(server, WorkerMixin)
        server.idle_timeout = 30
        if isinstance(server, socketserver.UDPServer):
            assert isinstance(self._network_server, RelayPorts)
            self._network_server.extra.callback(routing.bind(spec, server.socket))
            if spec.module == "mangler":
                try:
                    self._network_server.adjacent(routing, spec)
                except OSError:
                    self._network_server.stop()
                    raise


def services(group: str, standalone: bool = False) -> list[Service]:
    chosen = selected(group, standalone)
    return build(chosen, group, standalone)


def launch(cls):
    ServicesFactory(
        build([item.value for item in cls.listeners], cls.__name__, True)
    ).start()


def build(chosen, group, standalone):
    if not chosen and standalone:
        raise ValueError(f"No {group} services selected")
    if chosen:
        rpc_token()
    routing = Peers()
    result = []
    with ExitStack() as cleanup:
        for name in chosen:
            for config in endpoints(name):
                from .registry import service_type

                server = service_type(name)(config, routing)
                cleanup.callback(server.stop)
                result.append(server)
        cleanup.pop_all()
    return result


def run(group: str) -> None:
    ServicesFactory(services(group, standalone=True)).start()
