import asyncio

from aioquic.quic.events import ConnectionTerminated

import core.contracts.gamespy.relay.wire as wire

from .path import PeerPath
from .tunnel import Tunnel


class PlayerTunnel(Tunnel):
    def __init__(self, *args, adapter, **kwargs):
        super().__init__(*args, **kwargs)
        self.adapter = adapter
        self.ready = asyncio.Event()

    def send_peer(self, path, kind, payload):
        if self._transport is None:
            return
        self._transport.sendto(path.packet(kind, payload), path.addr)

    def datagram_received(self, data, addr):
        if not isinstance(data, bytes):
            return
        if not data.startswith(wire.PREFIX):
            return super().datagram_received(data, addr)
        if (
            self.adapter.tunnel is self
            and self.adapter.auto
            and len(data) >= wire.HEAD.size
        ):
            _, cookie, index, _ = wire.HEAD.unpack_from(data)
            game = self.adapter.games.get((cookie, 1 - index))
            if game and game.path:
                game.path.accept(data, addr, self._transport, game.deliver)

    async def check_paths(self):
        while self.established:
            now = asyncio.get_running_loop().time()
            for game in self.adapter.games.values():
                if game.next_offer <= now and now - game.last < 115:
                    self.send(wire.AUTO, game.role, b"")
                    game.next_offer = now + (10 if game.path else 0.25)
                if game.path:
                    game.path.probe(self._transport)
            await asyncio.sleep(0.2)

    def quic_event_received(self, event):
        super().quic_event_received(event)
        if isinstance(event, ConnectionTerminated):
            self.established = False
            if self.adapter.tunnel is self:
                self.adapter.tunnel = None

    def receive(self, kind, role, payload):
        if kind == wire.READY:
            if self.adapter.epoch and self.adapter.epoch != payload:
                for game in self.adapter.games.values():
                    for init in game.inits.values():
                        self.send(wire.NAT, game.role, init)
            self.adapter.epoch = payload
            self.adapter.tunnel = self
            self.ready.set()
        elif self.adapter.tunnel is self and kind == wire.AVAILABLE:
            self.adapter.qr.reply(role, payload)
        elif self.adapter.tunnel is self and role in self.adapter.games:
            if kind == wire.PATH and self.adapter.auto and len(payload) == 70:
                game = self.adapter.games[role]
                if not game.path or game.path.offer != payload:
                    game.path = PeerPath(role, payload)
                return
            self.adapter.games[role].deliver(kind, payload)
