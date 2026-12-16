"""Select DWC services by registry name, allowing standalone and combined launches."""

from core.settings import runtime_options
import socket
from contextlib import ExitStack
from ipaddress import ip_address
from uuid import NAMESPACE_URL, uuid5

from core.configs import CONFIG, ServerConfig
from core.contracts.dwc.services import GENERATIONS, ServiceName, rpc_token
from frontends.library.abstractions.client import ClientBase
from frontends.library.abstractions.connections import WorkerMixin
from frontends.library.abstractions.server_launcher import ServiceBase, ServicesFactory
from frontends.library.network.http_handler import HttpService
from frontends.library.network.tcp_handler import TcpService

from .transport import RateLimit, TerminalHandler

# NAS and Plaza share a default port in separate reference deployments.
# Use a distinct Plaza port here so the complete set can run on one host.
LISTENERS = {
    ServiceName.NAS: ("NAS", 8090),
    ServiceName.STATS: ("DWC_GAMESTATS2", 18087),
    ServiceName.DLS1: ("DLS1", 8091),
    ServiceName.WC24: ("WIICONNECT24", 8097),
    ServiceName.WAPP: ("WAPP", 8098),
    ServiceName.MKW: ("MKW_RACE", 8086),
    ServiceName.GTS: ("PKMN_GTS", 8087),
    ServiceName.PLAZA: ("PKMN_PLAZA", 8092),
    ServiceName.VLDT: ("PKMN_VLDT", 8088),
    ServiceName.GAMESYNC: ("PKMN_GAMESYNC", 8089),
    ServiceName.GEN4: ("PKMN_GLOBAL_TERMINAL_GEN4", 12400),
    ServiceName.GEN5: ("PKMN_GLOBAL_TERMINAL_GEN5", 12401),
}


def selected(standalone: bool = False) -> list[ServiceName]:
    names = runtime_options.get("UNISPY_DWC_SERVICES")
    if names is None:
        configured = [name for name in LISTENERS if name in CONFIG.servers]
        return list(LISTENERS) if standalone and not configured else configured
    if names.strip().lower() == "all":
        return list(LISTENERS)
    by_name = {name.lower(): name for name in LISTENERS}
    result: list[ServiceName] = []
    for key in names.lower().split(","):
        if key := key.strip():
            if key not in by_name or by_name[key] in result:
                raise ValueError(f"Invalid or duplicate DWC service {key}")
            result.append(by_name[key])
    return result


def configuration(name: ServiceName) -> ServerConfig:
    prefix, port = LISTENERS[name]
    entry = CONFIG.servers.get(name)
    host = (
        entry.listening_address
        if entry
        else runtime_options.get("UNISPY_DWC_BIND_IP", "0.0.0.0")
    )
    if entry:
        port = entry.listening_port
    if bind := runtime_options.get(f"UNISPY_{prefix}_BIND"):
        host, _, raw = bind.rpartition(":")
        if host.startswith("[") and host.endswith("]"):
            host = host[1:-1]
        elif ":" in host:
            raise ValueError("Enclose IPv6 addresses in brackets")
        if not raw.isascii() or not raw.isdecimal():
            raise ValueError("Expected listener IP and port")
        port = int(raw)
    host = str(ip_address(host))
    if not 0 <= port <= 65535:
        raise ValueError("Invalid DWC port")
    identity = f"unispy:dwc:{name}:{socket.gethostname()}:{host}:{port}"
    return ServerConfig(
        server_name=name,
        protocol="dwc",
        listening_address=host,
        listening_port=port,
        server_id=entry.server_id if entry else uuid5(NAMESPACE_URL, identity),
    )


class Service(ServiceBase):
    protocol_client: type[ClientBase]

    def __init__(self, name: ServiceName):
        config = configuration(name)
        prefix, _ = LISTENERS[name]
        rate = RateLimit(
            int(
                runtime_options.get(
                    f"UNISPY_{prefix}_MAX_REQUESTS_PER_SEC_PER_IP", "120"
                )
            )
        )
        if name in GENERATIONS:

            class Handler(TerminalHandler):
                limiter = rate

            class Terminal(TcpService):
                handler_cls = Handler

            super().__init__(config, self.protocol_client, Terminal)
        else:
            ListenerClient = type(
                "ListenerClient", (self.protocol_client,), {"limiter": rate}
            )

            super().__init__(config, ListenerClient, HttpService)
        server = self._network_server._server
        assert isinstance(server, WorkerMixin)
        server.idle_timeout = 30


def services(standalone: bool = False) -> list[Service]:
    return build(selected(standalone), standalone)


def launch(cls):
    ServicesFactory(
        build([ServiceName(item.value) for item in cls.listeners], True)
    ).start()


def build(names, standalone):
    from .registry import service_type

    if not names and standalone:
        raise ValueError("No DWC services selected")
    if names:
        rpc_token()
    with ExitStack() as cleanup:
        result = []
        for name in names:
            listener = service_type(name)(name)
            cleanup.callback(listener.stop)
            result.append(listener)
        cleanup.pop_all()
        return result


if __name__ == "__main__":
    ServicesFactory(services(standalone=True)).start()
