"""Run SSL Edge alone or alongside GameSpy with the common service registry."""

import os
import socket
import socketserver
from uuid import NAMESPACE_URL, uuid5

from pydantic import TypeAdapter

from core.configs import CONFIG, ServerConfig
from frontends.library.abstractions.client import ClientBase
from frontends.library.abstractions.connections import ServerParams
from frontends.library.abstractions.server_launcher import ServiceBase, ServicesFactory
from frontends.library.network.tcp_handler import TcpService
from frontends.ssl_edge.config import EdgeConfig
from frontends.ssl_edge.edge import Edge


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

        service = self

        class Handler(socketserver.BaseRequestHandler):
            def handle(self) -> None:
                try:
                    edge.handle(self.request)
                except (OSError, ValueError) as exc:
                    # Do not log packet bytes, private key paths or upstream responses.
                    service._logger.debug(
                        f"SSL Edge closed connection ({type(exc).__name__})"
                    )

        class Listener(TcpService):
            handler_cls = Handler

            def __init__(self, param: ServerParams) -> None:
                super().__init__(
                    ServerParams(
                        param.config,
                        param.client_cls,
                        param.logger,
                        max_workers=edge.config.max_connections,
                        drain_grace_secs=edge.config.drain_grace_secs,
                        on_drain_timeout=edge.close,
                    )
                )

        super().__init__(config, ClientBase, Listener)


if __name__ == "__main__":
    ServicesFactory([Service()]).start()
