"""Authenticated session management for the optional GameSpy UDP relay."""

from core.configs import CONFIG
from core.contracts.relay import token
from frontends.library.abstractions.server_launcher import ServiceBase
from frontends.library.network.http_handler import HttpService
from frontends.library.network.http_wire import RateLimit

from ..node import Node
from .client import Control


class Service(ServiceBase):
    def __init__(self):
        config = CONFIG.servers["URS"]
        auth = ("Bearer " + token()).encode()
        relay = Node(config)

        class Client(Control):
            credential = auth
            node = relay
            rate = RateLimit(120)

        class Server(HttpService):
            def start(self):
                relay.leases.bind(self.unispy_param.config)
                relay.thread.start()
                super().start()

            def stop(self):
                try:
                    super().stop()
                finally:
                    relay.close()

        try:
            super().__init__(
                config_name="URS", client_cls=Client, network_server_cls=Server
            )
        except Exception:
            relay.close()
            raise
