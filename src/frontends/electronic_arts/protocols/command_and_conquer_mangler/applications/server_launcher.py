from frontends.library.abstractions.server_launcher import ServicesFactory
from frontends.library.extentions.debug_helper import DebugHelper
import socket
from ipaddress import ip_address

from core.contracts.listeners import Endpoint
from frontends.library.network.listener import Service as ListenerService
from frontends.library.network.listener import UdpService
from frontends.library.abstractions.connections import ServerParams
from frontends.library.transport.peers import Peers

from .client import Client


class ManglerUdpService(UdpService):
    """Replies must originate from the selected base port and its three neighbours."""

    def __init__(self, param: ServerParams):
        host = ip_address(param.config.listening_address)
        port = param.config.listening_port
        if (
            host.version != 4
            or host.is_unspecified
            or host.is_multicast
            or not 1 <= port <= 65532
        ):
            raise ValueError(
                "CNCMangler requires assigned IPv4 addresses and four available UDP ports"
            )
        super().__init__(param)

    def bind_peers(self, peers: Peers, spec: Endpoint):
        super().bind_peers(peers, spec)
        config = self.unispy_param.config
        for offset in range(1, 4):
            sock = self.extra.enter_context(
                socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            )
            sock.bind((config.listening_address, config.listening_port + offset))
            self.extra.callback(peers.bind(spec, sock))


class Service(ListenerService):
    requests_per_second = 200
    protocol_client = Client
    listeners = ("CNCMangler",)

    def __init__(self, routing: Peers | None = None) -> None:
        super().__init__(
            config_name="CNCMangler",
            client_cls=Client,
            network_server_cls=ManglerUdpService,
            routing=routing,
        )


if __name__ == "__main__":
    service = Service()
    helper = DebugHelper("./frontends/", ServicesFactory([service]))
    helper.start()
