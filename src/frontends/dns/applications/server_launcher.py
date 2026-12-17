from contextlib import ExitStack
from pathlib import Path

from frontends.dns.aggregates.resolver import Resolver, Settings, load
from frontends.library.abstractions.server_launcher import ServiceBase, ServicesFactory
from frontends.library.network.tcp_handler import TcpService
from frontends.library.network.udp_handler import FullDatagramServer, UdpService

from .client import ListenerConfig, TcpClient, UdpClient


class DNSDatagramServer(FullDatagramServer):
    allow_reuse_address = False


class DNSDatagrams(UdpService):
    server_cls = DNSDatagramServer


class ServiceUDP(ServiceBase):
    requires_backend = False

    def __init__(self, resolver: Resolver):
        settings = resolver.settings
        super().__init__(
            config_name=ListenerConfig(
                protocol="dns",
                server_name="DNSUDP",
                server_id=settings.udp_server_id,
                listening_address=str(settings.listening_address),
                listening_port=settings.listening_port,
                resolver=resolver,
            ),
            client_cls=UdpClient,
            network_server_cls=DNSDatagrams,
        )


class ServiceTCP(ServiceBase):
    requires_backend = False

    def __init__(self, resolver: Resolver, port: int):
        settings = resolver.settings
        super().__init__(
            config_name=ListenerConfig(
                protocol="dns",
                server_name="DNSTCP",
                server_id=settings.tcp_server_id,
                listening_address=str(settings.listening_address),
                listening_port=port,
                resolver=resolver,
            ),
            client_cls=TcpClient,
            network_server_cls=TcpService,
        )


def services(settings: Settings | None = None) -> list[ServiceBase]:
    settings = settings or load()
    if not settings or not settings.enabled:
        return []
    resolver = Resolver(settings)
    with ExitStack() as rollback:
        udp = ServiceUDP(resolver)
        rollback.callback(udp.stop)
        tcp = ServiceTCP(resolver, udp.config.listening_port)
        rollback.pop_all()
    return [udp, tcp]


if __name__ == "__main__":
    from frontends.library.extentions.debug_helper import DebugHelper

    DebugHelper.watch_if_requested(Path(__file__).resolve().parents[1])
    launchers = services()
    if not launchers:
        raise SystemExit("DNS is disabled or common/dns/dns.json is missing")
    ServicesFactory(launchers).start()
