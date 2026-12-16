"""SSL Edge handshake selection and forwarding to preconfigured upstreams."""

from __future__ import annotations

import socket
from collections.abc import Iterator
from concurrent.futures import Future
from contextlib import closing, contextmanager, suppress
from ipaddress import ip_address
from threading import Lock, Thread
from time import monotonic

from frontends.deployments.ssl_edge.config import Address, EdgeConfig
from frontends.library.network.tls.acceptor import TlsAcceptor

from .relay import relay


def _resolve(address: Address, timeout: float) -> list[Address]:
    """Resolve operator DNS at startup, never from client-supplied names."""
    result: Future[list[Address]] = Future()

    def lookup() -> None:
        try:
            addrs = socket.getaddrinfo(*address, type=socket.SOCK_STREAM)
            resolved = [
                (str(addr[0]), address[1])
                for *_, addr in addrs
                if not ip_address(addr[0]).is_unspecified
            ]
            if not resolved:
                raise ValueError("No usable addresses for SSL Edge upstream")
            result.set_result(resolved)
        except (OSError, ValueError, OverflowError) as exc:
            result.set_exception(exc)

    Thread(target=lookup, daemon=True, name="SSL-Edge-DNS").start()
    return result.result(timeout=timeout)


def _proxy_header(sock: socket.socket) -> bytes:
    peer, local = sock.getpeername(), sock.getsockname()
    version = ip_address(peer[0]).version
    if ip_address(local[0]).version != version:
        raise ValueError("Inconsistent PROXY address families")
    return f"PROXY TCP{version} {peer[0]} {local[0]} {peer[1]} {local[1]}\r\n".encode(
        "ascii"
    )


class Edge(TlsAcceptor):
    """Share read-only certificate sets and resolved endpoints across workers."""

    def __init__(self, config: EdgeConfig):
        super().__init__(config)
        self.settings = config
        self._active: set[socket.socket] = set()
        self._lock = Lock()
        self._closed = False
        self.upstreams = _resolve(
            config.upstream_addr, config.upstream_connect_timeout_secs
        )
        self.dnas = (
            _resolve(
                config.sce_dnas_upstream_addr, config.upstream_connect_timeout_secs
            )
            if config.sce_dnas_upstream_addr and config.allow_legacy
            else None
        )

    def close(self) -> None:
        """Interrupt outstanding upstream operations when listener grace expires."""
        with self._lock:
            self._closed = True
            for sock in self._active:
                with suppress(OSError):
                    sock.shutdown(socket.SHUT_RDWR)

    @contextmanager
    def _connect(self, targets: list[Address]) -> Iterator[socket.socket]:
        deadline = monotonic() + self.settings.upstream_connect_timeout_secs
        last_error = None
        for addr in targets:
            remaining = deadline - monotonic()
            if remaining <= 0:
                break
            family = socket.AF_INET6 if ":" in addr[0] else socket.AF_INET
            with socket.socket(family, socket.SOCK_STREAM) as upstream:
                with self._lock:
                    if self._closed:
                        raise ConnectionAbortedError("SSL Edge is shutting down")
                    self._active.add(upstream)
                try:
                    upstream.settimeout(remaining)
                    try:
                        upstream.connect(addr)
                    except OSError as exc:
                        last_error = exc
                        continue
                    yield upstream
                    return
                finally:
                    with self._lock:
                        self._active.discard(upstream)
        raise ConnectionError("Cannot connect to SSL Edge upstream") from last_error

    def handle(self, sock: socket.socket) -> None:
        config = self.settings
        stream, dnas = self.accept(sock)
        dedicated = dnas and self.dnas is not None
        with closing(stream):
            targets = self.dnas if dedicated and self.dnas else self.upstreams
            with self._connect(targets) as upstream:
                if config.upstream_proxy_protocol and not dedicated:
                    upstream.settimeout(config.write_timeout_secs)
                    upstream.sendall(_proxy_header(sock))
                relay(stream, upstream, config)
