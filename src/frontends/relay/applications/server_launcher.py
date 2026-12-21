"""Authenticated session management for the shared UniSpy UDP relay."""

from core.configs import CONFIG
from frontends.library.abstractions.server_launcher import ServiceBase, ServicesFactory
from frontends.library.network.http_handler import HttpService
from frontends.library.network.http_wire import RateLimit
from frontends.relay.node import Node
from frontends.relay.policy import token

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


if __name__ == "__main__":
    import argparse
    from pathlib import Path

    parser = argparse.ArgumentParser()
    parser.add_argument("--deployment")
    parser.add_argument("--quic-config", type=Path)
    args = parser.parse_args()
    services: list[ServiceBase] = []
    if args.quic_config:
        from frontends.relay.quic.server_launcher import Service as QuicService
        from frontends.relay.quic.settings import Relay

        services.append(
            QuicService(Relay.model_validate_json(args.quic_config.read_bytes()))
        )
    services.append(Service())
    ServicesFactory(services).start()
