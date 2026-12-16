import asyncio
import secrets
import socket

from aioquic.quic.events import ConnectionTerminated

import core.contracts.gamespy.relay.wire as wire
from frontends.library.network.relay.session import (
    TunnelConnection,
    open_client,
)

from .client import RelayClient
from .tunnel import Tunnel


class Server(Tunnel):
    epoch = secrets.token_bytes(16)
    identity = None

    def __init__(
        self, *args, keys, legs, port, allow_auto, qr_port, nat_host, qr_host, **kwargs
    ):
        super().__init__(*args, **kwargs)
        self.keys, self.legs, self.port = keys, legs, port
        self.allow_auto, self.qr_port = allow_auto, qr_port
        self.generation = secrets.token_bytes(16)
        self.nat_host, self.qr_host = nat_host, qr_host
        self.queries = set()
        self.client = None

    def quic_event_received(self, event):
        super().quic_event_received(event)
        if isinstance(event, ConnectionTerminated):
            self.established = False
            if self.client is not None:
                self.client.on_disconnected()
                self.client = None
            for task in self.queries:
                task.cancel()
            for leg in self.legs.values():
                if leg.peer is self:
                    leg.peer = None

    async def available(self, role, payload):
        loop = asyncio.get_running_loop()
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.setblocking(False)
            try:
                await loop.sock_connect(sock, (self.qr_host, self.qr_port))
                await loop.sock_sendall(sock, payload)
                reply = await asyncio.wait_for(loop.sock_recv(sock, 64), 1)
                if reply.startswith(bytes.fromhex("fefd09")):
                    self.send(wire.AVAILABLE, role, reply)
            except (OSError, TimeoutError):
                return

    def offer_path(self, role, leg, other):
        # Only use the validated address observed by QUIC, never an address
        # supplied in a game message. A relay-only client is never advertised.
        if not (
            leg.consent == self.generation
            and other
            and other.peer
            and other.consent == other.peer.generation
            and leg.ready
            and other.ready
        ):
            return
        remote = other.peer
        endpoints = []
        for peer in (self, remote):
            path = peer._quic._network_paths[0]
            if not path.is_validated or ":" in path.addr[0]:
                return
            endpoints.append(
                socket.inet_aton(path.addr[0]) + path.addr[1].to_bytes(2, "big")
            )
        pair = (self.generation, remote.generation, *endpoints)
        if not leg.offer or not other.offer or leg.offer[0] != pair:
            a, b = secrets.token_bytes(32), secrets.token_bytes(32)
            leg.offer = pair, endpoints[1] + a + b
            other.offer = (
                (remote.generation, self.generation, *reversed(endpoints)),
                endpoints[0] + b + a,
            )
        self.send(wire.PATH, role, leg.offer[1])
        remote.send(wire.PATH, other.role, other.offer[1])

    def receive(self, kind, role, payload):
        if kind == wire.HELLO:
            if payload not in self.keys or self.identity not in (None, payload):
                self.close(error_code=1)
                return
            if self.client is None:
                remote = self._quic._network_paths[0].addr
                self.client = open_client(
                    RelayClient,
                    "Relay",
                    remote,
                    self.send,
                    connection_type=TunnelConnection,
                )
                self.client.server = self
                self.client.on_connected()
        elif self.identity is None:
            return
        if self.client is not None:
            self.client.receive(kind, role, payload)
