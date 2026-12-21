import asyncio
import secrets
import socket

from aioquic.quic.events import ConnectionTerminated

import frontends.gamespy.protocols.quic_relay.contracts.wire as wire
from frontends.library.network.relay.session import (
    TunnelConnection,
    open_client,
)
from frontends.relay.quic.path_negotiation import PathNegotiation

from .client import RelayClient
from .tunnel import Tunnel


class Server(PathNegotiation, Tunnel):
    path_kind = wire.PATH
    path_version = wire.PEER_VERSION
    epoch = secrets.token_bytes(16)
    identity = None

    def __init__(
        self,
        *args,
        keys,
        legs,
        port,
        policy,
        allow_auto,
        qr_port,
        nat_host,
        qr_host,
        **kwargs,
    ):
        super().__init__(*args, **kwargs)
        self.keys, self.legs, self.port = keys, legs, port
        self.allow_auto, self.qr_port = allow_auto, qr_port
        self.generation = secrets.token_bytes(16)
        self.nat_host, self.qr_host = nat_host, qr_host
        self.queries = set()
        self.policy = policy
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
