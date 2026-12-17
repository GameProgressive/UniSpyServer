"""Terminate legacy GameSpy HTTPS in a dedicated process."""

import socketserver


from core.configs import CONFIG
from frontends.library.extentions.debug_helper import DebugHelper
from frontends.library.abstractions.client import ClientBase
from frontends.library.abstractions.connections import ServerParams
from frontends.library.abstractions.server_launcher import ServiceBase, ServicesFactory
from frontends.library.network.tcp_handler import (
    TcpConnection,
    TcpService,
    _ThreadingTcpServer,
)
from frontends.library.transport.local import LocalHandler, LocalSwitcher

from .config import EdgeConfig
from .edge import Edge


def _configuration() -> EdgeConfig:
    entry = CONFIG.servers["SSLEdge"]
    return EdgeConfig.from_config().model_copy(
        update={"bind_addr": (entry.listening_address, entry.listening_port)}
    )


class HandshakeHandler(LocalHandler):
    def execute(self, edge):
        edge.handle(self._client.connection.handler.request)


class Switcher(LocalSwitcher):
    def _process_raw_request(self):
        assert isinstance(self._client, Client)
        self.run(HandshakeHandler, self._client.edge)


class Client(ClientBase):
    edge: Edge

    def on_connected(self):
        super().on_connected()
        # TLS must peek the first bytes before any generic TCP read.
        Switcher(self, b"").handle()


class Service(ServiceBase):
    def __init__(self):
        edge = Edge(_configuration())

        class EdgeClient(Client):
            pass

        EdgeClient.edge = edge

        class Handler(socketserver.BaseRequestHandler):
            def handle(self) -> None:
                assert isinstance(self.server, _ThreadingTcpServer)
                conn = TcpConnection(self, self.server.unispy_param)
                try:
                    conn.on_connected()
                except (OSError, ValueError) as exc:
                    # Do not log packet bytes, private key paths or upstream responses.
                    conn.unispy_param.logger.debug(
                        f"SSL Edge closed connection ({type(exc).__name__})"
                    )

                finally:
                    conn.on_disconnected()

        class Listener(TcpService):
            handler_cls = Handler

            def __init__(self, param: ServerParams) -> None:
                super().__init__(
                    ServerParams(
                        param.config,
                        param.client_cls,
                        param.logger,
                        max_workers=edge.settings.max_connections,
                        drain_grace_secs=edge.settings.drain_grace_secs,
                        on_drain_timeout=edge.close,
                    )
                )

        super().__init__(
            config_name="SSLEdge", client_cls=EdgeClient, network_server_cls=Listener
        )


if __name__ == "__main__":
    service = Service()
    DebugHelper("./frontends/", ServicesFactory([service])).start()
