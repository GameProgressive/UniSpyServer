"""Authenticated session management for the optional GameSpy UDP relay."""

from core.settings import runtime_options
import socket
from ipaddress import IPv4Address
from uuid import NAMESPACE_URL, uuid5

from core.configs import ServerConfig
from core.contracts.relay import token
from frontends.library.abstractions.server_launcher import ServiceBase
from frontends.library.network.http_handler import HttpService
from frontends.library.network.http_wire import RateLimit

from ..node import Node
from .client import Control


class Service(ServiceBase):
    def __init__(self):
        bind = runtime_options.get("UNISPY_URS_API_BIND", "127.0.0.1:30720")
        host, _, port = bind.rpartition(":")
        config = ServerConfig(
            protocol="gamespy",
            server_name="URS",
            server_id=uuid5(NAMESPACE_URL, f"unispy:urs:{socket.gethostname()}:{bind}"),
            listening_address=str(IPv4Address(host)),
            listening_port=int(port),
        )
        auth = ("Bearer " + token()).encode()
        relay = Node(config)

        class Client(Control):
            credential = auth
            node = relay
            rate = RateLimit(120)

        class Server(HttpService):
            def start(self):
                relay.leases.info["client_port"] = (
                    self.unispy_param.config.listening_port
                )
                relay.thread.start()
                super().start()

            def stop(self):
                try:
                    super().stop()
                finally:
                    relay.close()

        try:
            super().__init__(config, Client, Server)
        except Exception:
            relay.close()
            raise
