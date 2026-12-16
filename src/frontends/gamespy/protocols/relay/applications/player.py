import asyncio

from aioquic.quic.events import ConnectionTerminated

import core.contracts.gamespy.relay.wire as wire

from .path import Identity, PeerPath
from .tunnel import Tunnel


class PlayerTunnel(Tunnel):
    def __init__(self, *args, adapter, **kwargs):
        super().__init__(*args, **kwargs)
        self.adapter = adapter
        self.ready = asyncio.Event()
        self.identity = Identity() if adapter.auto else None

    def send_peer(self, path, kind, payload):
        return (
            self._transport is not None
            and path.active()
            and path.send(self._transport, kind, payload)
        )

    def datagram_received(self, data, addr):
        if not isinstance(data, bytes):
            return
        if (
            self.adapter.tunnel is self
            and self.adapter.auto
            and addr[:2] != self._quic._network_paths[0].addr[:2]
        ):
            for game in self.adapter.games.values():
                if game.path and game.path.accept(
                    data, addr, self._transport, game.deliver
                ):
                    break
            return
        super().datagram_received(data, addr)

    async def check_paths(self):
        assert self.identity is not None
        rotate_at = asyncio.get_running_loop().time() + 6 * 86400
        while self.established:
            now = asyncio.get_running_loop().time()
            if now >= rotate_at:
                self.identity = Identity()
                rotate_at = now + 6 * 86400
            for game in self.adapter.games.values():
                if game.next_offer <= now and now - game.last < 115:
                    self.send(
                        wire.AUTO,
                        game.role,
                        wire.PEER_VERSION
                        + (self.identity.der if game.role[1] else b""),
                    )
                    game.next_offer = now + (8 if game.path else 0.3)
                if game.path:
                    game.path.probe(self._transport)
            await asyncio.sleep(0.05)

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
            game = self.adapter.games[role]
            if kind == wire.PATH:
                if (
                    self.adapter.auto
                    and self.identity is not None
                    and payload.startswith(wire.PEER_VERSION)
                ):
                    offer = payload[len(wire.PEER_VERSION) :]
                    if len(offer) < 38:
                        return
                    if game.path and game.path.offer == offer:
                        game.path.renew()
                    else:
                        try:
                            game.path = PeerPath(role, offer, self.identity)
                        except ValueError:
                            game.path = None
                return
            game.deliver(kind, payload)
