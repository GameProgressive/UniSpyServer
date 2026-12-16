import asyncio
import hashlib
import secrets
import socket

from aioquic.quic.events import ConnectionTerminated

import core.contracts.gamespy.relay.requests as fnt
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

    def offer_path(self, role, leg, other):
        if not (
            leg.consent == self.generation
            and other
            and other.peer
            and other.consent == other.peer.generation
            and leg.ready
            and other.ready
        ):
            return
        left, right = (leg, other) if role[1] == 0 else (other, leg)
        if left.pending_grant or asyncio.get_running_loop().time() < left.next_grant:
            return
        peers = []
        endpoints = []
        for member in (left, right):
            peer = member.peer
            path = peer._quic._network_paths[0]
            if not path.is_validated or ":" in path.addr[0]:
                return
            ip, port = path.addr[:2]
            endpoints.append(socket.inet_aton(ip) + port.to_bytes(2, "big"))
            peers.append(
                fnt.Endpoint(
                    ip=ip,
                    port=port,
                    generation=peer.generation.hex(),
                    identity=hashlib.sha256(peer.identity).hexdigest(),
                    ready=member.ready,
                    consent=member.consent == peer.generation,
                )
            )
        cert = right.certificate
        if not cert or len(self.queries) >= 32:
            return
        left.pending_grant = True

        async def request():
            try:
                grant = await self.policy.authorize(role[0], tuple(peers), cert)
                for member, observed in zip((left, right), peers):
                    if (
                        self.legs.get(member.role) is not member
                        or not member.peer
                        or not member.peer._quic._network_paths[0].is_validated
                        or member.peer.generation.hex() != observed.generation
                        or member.peer._quic._network_paths[0].addr[:2]
                        != (str(observed.ip), observed.port)
                    ):
                        return
                if not grant or right.certificate != cert:
                    return
                left.peer.send(
                    wire.PATH,
                    left.role,
                    wire.PEER_VERSION + endpoints[1] + grant + cert,
                )
                right.peer.send(
                    wire.PATH, right.role, wire.PEER_VERSION + endpoints[0] + grant
                )
                left.next_grant = asyncio.get_running_loop().time() + 2
            finally:
                left.pending_grant = False

        left.next_grant = asyncio.get_running_loop().time() + 0.5
        task = asyncio.create_task(request())
        self.queries.add(task)
        task.add_done_callback(self.queries.discard)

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
