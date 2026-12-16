from __future__ import annotations

import socket
import ssl
from typing import TYPE_CHECKING

from .certificates import ConsoleCertificates
from .config import EdgeConfig
from .modern import modern_context

if TYPE_CHECKING:
    from .legacy import LegacySocket


class TlsAcceptor:
    """TLS termination shared by SSL Edge and protocol-specific TCP listeners."""

    def __init__(self, config: EdgeConfig):
        self.config = config
        self.modern = modern_context(config)
        self.console = ConsoleCertificates(config) if config.allow_legacy else None

    def accept(self, sock: socket.socket) -> tuple[ssl.SSLSocket | LegacySocket, bool]:
        config = self.config
        if self.console is not None:
            from .legacy import accept, peek_hello

            hello = peek_hello(sock, config.client_hello_timeout_secs)
            if hello.path != "modern":
                identity = self.console.select(hello)
                stream = accept(sock, hello, identity, config.handshake_timeout_secs)
                return (
                    stream,
                    hello.path == "sce_dnas"
                    and config.sce_dnas_upstream_addr is not None,
                )
        else:
            sock.settimeout(config.client_hello_timeout_secs)
            if not sock.recv(1, socket.MSG_PEEK):
                raise ConnectionError("Expected a TLS handshake")
        # wrap_socket detaches its argument. Keep the accepted descriptor valid
        # for the shared TCP listener's shutdown and connection tracking.
        with sock.dup() as accepted:
            accepted.settimeout(config.handshake_timeout_secs)
            return self.modern.wrap_socket(
                accepted, server_side=True, suppress_ragged_eofs=False
            ), False
