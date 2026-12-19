"""A v2 connection owns one room seat. Routing metadata never comes from game data."""

import asyncio

from aioquic.quic.events import ConnectionTerminated

from frontends.library.network.quic.fragmentation import (
    MAX_PAYLOAD,
    Reassembly,
    fragments,
)
from frontends.library.network.quic.tunnel import DatagramTunnel

from . import wire


class Tunnel(DatagramTunnel):
    alpn = wire.ALPN

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.sequence = 0
        self.parts = Reassembly()

    def send_packet(self, packet: bytes):
        self.sequence = (self.sequence + 1) & 0xFFFFFFFF
        for kind, payload in fragments(self.sequence, packet, wire.GAME, wire.FRAGMENT):
            self.send_frame(bytes([kind]) + payload)

    def receive_frame(self, frame: bytes):
        if not frame or len(frame) > MAX_PAYLOAD + 1:
            return
        kind, payload = frame[0], frame[1:]
        if kind in (wire.HELLO, wire.READY):
            self.control(kind, payload)
        elif self.authorized():
            if kind == wire.FRAGMENT:
                payload = self.parts.add(payload)
            elif kind != wire.GAME:
                return
            if payload is not None:
                self.deliver(payload)

    def quic_event_received(self, event):
        super().quic_event_received(event)
        if isinstance(event, ConnectionTerminated):
            self.established = False
            self.detach()

    def control(self, kind, payload):
        raise NotImplementedError

    def authorized(self) -> bool:
        raise NotImplementedError

    def deliver(self, payload):
        raise NotImplementedError

    def detach(self):
        raise NotImplementedError


class PlayerTunnel(Tunnel):
    def __init__(self, *args, adapter, **kwargs):
        super().__init__(*args, **kwargs)
        self.adapter = adapter
        self.ready = asyncio.Event()

    def register(self, key):
        self.send_frame(bytes([wire.HELLO]) + key)

    def control(self, kind, payload):
        if kind == wire.READY and not payload:
            self.adapter.tunnel = self
            self.ready.set()

    def authorized(self):
        return self.adapter.tunnel is self

    def deliver(self, payload):
        self.adapter.transport.sendto(payload)

    def detach(self):
        if self.authorized():
            self.adapter.tunnel = None
