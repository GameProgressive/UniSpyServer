"""Bounded bidirectional transfer with independent read and write deadlines."""

from __future__ import annotations

import selectors
import socket
import ssl
from time import monotonic
from typing import TYPE_CHECKING

from frontends.deployments.ssl_edge.config import EdgeConfig

if TYPE_CHECKING:
    from frontends.library.network.tls.legacy import LegacySocket


class _Direction:
    """At most one chunk can await delivery in each direction."""

    def __init__(
        self,
        source: socket.socket | LegacySocket,
        target: socket.socket | LegacySocket,
        config: EdgeConfig,
        limit: int | None = None,
    ):
        self.source = source
        self.target = target
        self.remaining = limit
        self.config = config
        self.deadline = monotonic() + config.idle_timeout_secs
        self.data: bytes | None = None
        self.peer_closed = False
        self.closed = False
        self.event = selectors.EVENT_READ

    @property
    def stream(self):
        return self.target if self.data is not None else self.source

    def pending(self) -> bool:
        return (
            self.data is None
            and self.event == selectors.EVENT_READ
            and (
                isinstance(self.source, ssl.SSLSocket)
                or not isinstance(self.source, socket.socket)
            )
            and self.source.pending() > 0
        )

    def _close_write(self):
        # Initiate TLS close_notify without waiting for the peer to reciprocate.
        if isinstance(self.target, ssl.SSLSocket):
            self.target.setblocking(False)
            try:
                self.target.unwrap()
                self.peer_closed = True
            except ssl.SSLWantReadError:
                pass
        else:
            if not isinstance(self.target, socket.socket):
                self.target.settimeout(self.config.write_timeout_secs)
            self.target.shutdown(socket.SHUT_WR)

    def advance(self) -> None:
        try:
            if self.data == b"":
                self._close_write()
                self.closed = True
            elif self.data is not None:
                if isinstance(self.target, socket.socket):
                    sent = self.target.send(self.data)
                    if not sent:
                        raise ConnectionError("SSL Edge write failed")
                    self.data = self.data[sent:]
                else:
                    self.target.settimeout(max(0.001, self.deadline - monotonic()))
                    self.target.sendall(self.data)
                    self.data = b""
                if not self.data:
                    self.data = None
                    self.event = selectors.EVENT_READ
                    self.deadline = monotonic() + self.config.idle_timeout_secs
            else:
                if not isinstance(self.source, socket.socket):
                    self.source.settimeout(max(0.001, self.deadline - monotonic()))
                try:
                    self.data = self.source.recv(16384)
                except ssl.SSLZeroReturnError:
                    # Only an authenticated close_notify finishes the read side.
                    self.data = b""
                if self.remaining is not None:
                    self.remaining -= len(self.data)
                    if self.remaining < 0:
                        raise ValueError("SSL Edge request limit exceeded")
                self.event = selectors.EVENT_WRITE
                self.deadline = monotonic() + self.config.write_timeout_secs
        except ssl.SSLWantReadError:
            self.event = selectors.EVENT_READ
        except ssl.SSLWantWriteError:
            self.event = selectors.EVENT_WRITE
        except BlockingIOError:
            pass


def relay(
    client: ssl.SSLSocket | LegacySocket, upstream: socket.socket, config: EdgeConfig
) -> None:
    """Use a single worker per connection so the TLS stack is never shared."""
    upstream.setblocking(False)
    if isinstance(client, ssl.SSLSocket):
        client.setblocking(False)
    incoming = _Direction(client, upstream, config, config.max_http_bytes)
    outgoing = _Direction(upstream, client, config)
    directions = [incoming, outgoing]
    with selectors.DefaultSelector() as poll:
        while directions:
            budget = min(d.deadline for d in directions) - monotonic()
            if budget <= 0:
                raise TimeoutError("SSL Edge transfer timed out")
            events: dict[int, int] = {}
            for d in directions:
                fd = d.stream.fileno()
                events[fd] = events.get(fd, 0) | d.event
            for fd, mask in events.items():
                poll.register(fd, mask)
            pending = [d for d in directions if d.pending()]
            ready = {
                key.fd: mask for key, mask in poll.select(0 if pending else budget)
            }
            for fd in events:
                poll.unregister(fd)
            for d in directions:
                if d in pending or ready.get(d.stream.fileno(), 0) & d.event:
                    d.advance()
            # Successful unwrap consumed the peer alert. Never read plaintext
            # from an unwrapped TLS socket, even if its TCP stream stays open.
            if outgoing.peer_closed and incoming.data is None:
                return
            directions = [d for d in directions if not d.closed]
