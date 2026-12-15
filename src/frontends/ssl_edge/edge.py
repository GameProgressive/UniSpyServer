"""SSL Edge handshake selection and forwarding to preconfigured upstreams."""

from __future__ import annotations

import socket
import ssl
from collections.abc import Iterator
from concurrent.futures import Future
from contextlib import closing, contextmanager, suppress
from ipaddress import ip_address
from threading import Lock, Thread
from time import monotonic
from typing import TYPE_CHECKING

from .config import Address, EdgeConfig, IdentityFiles
from .relay import relay

if TYPE_CHECKING:
    from .legacy import Identity, LegacySocket
    from .legacy_hello import ClientHello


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


def _context(files: IdentityFiles | None) -> ssl.SSLContext:
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.options |= ssl.OP_NO_RENEGOTIATION
    if files is not None:
        # An encrypted key must fail on startup instead of waiting for a prompt.
        context.load_cert_chain(*files, password=lambda: b"")
    return context


def _modern(config: EdgeConfig) -> ssl.SSLContext:
    contexts = {
        name: _context(files) for name, files in config.modern_host_certs.items()
    }
    files = config.modern_identity or config.default_identity
    try:
        root = _context(files)
    except ssl.SSLError:
        if not config.allow_legacy or config.modern_identity is not None:
            raise
        # Console certificates can be unsuitable for the modern TLS stack.
        root = _context(None)
        files = None

    def select_cert(client, host, _initial):
        context = contexts.get(host.lower().removesuffix(".")) if host else None
        if context:
            client.context = context
        elif files is None:
            return ssl.ALERT_DESCRIPTION_UNRECOGNIZED_NAME
        return None

    root.sni_callback = select_cert
    return root


class _Console:
    def __init__(self, config: EdgeConfig):
        from .legacy import Identity

        assert config.default_identity
        self.default = Identity.load(*config.default_identity)
        self.by_host = {
            name: Identity.load(*files) for name, files in config.host_certs.items()
        }
        self.record = (
            Identity.load(*config.tls_record_identity)
            if config.tls_record_identity
            else self.default
        )
        self.by_path: dict[str, Identity] = {}
        if config.nds_identity:
            self.by_path["ntr_nitro"] = self.by_path["twl_dsi"] = Identity.load(
                *config.nds_identity
            )
        for path, files in (
            ("sce_dnas", config.sce_dnas_identity),
            ("gamespy_sdk", config.gamespy_identity),
        ):
            self.by_path[path] = Identity.load(*files) if files else self.default

    def select(self, hello: ClientHello) -> Identity:
        if hello.path in self.by_path:
            return self.by_path[hello.path]
        fallback = self.record if hello.framing == "tls_record" else self.default
        return self.by_host.get(hello.sni or "", fallback)


class TlsAcceptor:
    """TLS termination shared by SSL Edge and protocol-specific TCP listeners."""

    def __init__(self, config: EdgeConfig):
        self.config = config
        self.modern = _modern(config)
        self.console = _Console(config) if config.allow_legacy else None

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


class Edge(TlsAcceptor):
    """Share read-only certificate sets and resolved endpoints across workers."""

    def __init__(self, config: EdgeConfig):
        super().__init__(config)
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
        deadline = monotonic() + self.config.upstream_connect_timeout_secs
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
        config = self.config
        stream, dedicated = self.accept(sock)
        with closing(stream):
            targets = self.dnas if dedicated and self.dnas else self.upstreams
            with self._connect(targets) as upstream:
                if config.upstream_proxy_protocol and not dedicated:
                    upstream.settimeout(config.write_timeout_secs)
                    upstream.sendall(_proxy_header(sock))
                relay(stream, upstream, config)
