"""Run SSL Edge alone or alongside GameSpy with the common service registry."""

import os
import socket
import socketserver
from uuid import NAMESPACE_URL, uuid5

from pydantic import TypeAdapter

from core.configs import CONFIG, ServerConfig
from frontends.deployments.ssl_edge.config import EdgeConfig
from frontends.deployments.ssl_edge.edge import Edge
from frontends.library.abstractions.client import ClientBase
from frontends.library.abstractions.connections import ServerParams
from frontends.library.abstractions.server_launcher import ServiceBase, ServicesFactory
from frontends.library.network.tcp_handler import (
    TcpConnection,
    TcpService,
    _ThreadingTcpServer,
)
from frontends.library.transport.local import LocalHandler, LocalSwitcher


def enabled() -> bool:
    value = os.getenv("UNISPY_SSL_EDGE_ENABLED")
    return (
        "SSLEdge" in CONFIG.servers
        if value is None
        else TypeAdapter(bool).validate_python(value)
    )


def _configuration() -> EdgeConfig:
    values = dict(os.environ)
    entry = CONFIG.servers.get("SSLEdge")
    if entry:
        host = entry.listening_address
        if ":" in host:
            host = f"[{host}]"
        values.setdefault("UNISPY_SSL_EDGE_BIND_ADDR", f"{host}:{entry.listening_port}")
    return EdgeConfig.from_env(values)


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
    def __init__(self, settings: EdgeConfig | None = None):
        settings = settings or _configuration()
        edge = Edge(settings)
        host, port = settings.bind_addr
        entry = CONFIG.servers.get("SSLEdge")
        server_id = (
            entry.server_id
            if entry
            else uuid5(
                NAMESPACE_URL, f"unispy:edge:{socket.gethostname()}:{host}:{port}"
            )
        )
        config = ServerConfig(
            protocol="common",
            server_name="SSLEdge",
            server_id=server_id,
            listening_address=host,
            listening_port=port,
        )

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

        super().__init__(config, EdgeClient, Listener)


if __name__ == "__main__":
    ServicesFactory([Service()]).start()
