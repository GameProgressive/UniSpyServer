"""Protocol-neutral v2 relay fixture. No game servers or database required."""

import asyncio
import secrets
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic
from unittest.mock import Mock

from core.contracts.relay_requests import LeaseResult
from frontends.relay.quic import wire
from frontends.relay.quic.player_launcher import Adapter
from frontends.relay.quic.server import ServerTunnel, provision, running
from frontends.relay.quic.settings import Player, Relay
from frontends.relay.quic.transport import reconnect
from frontends.relay.quic.tunnel import PlayerTunnel


class RelayTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.paths = [root / str(i) for i in range(4)]
        for path in self.paths:
            path.write_text(secrets.token_hex(32))
        self.settings = Relay.model_validate(
            {
                "version": 2,
                "rooms": [
                    {"protocol": "ea", "label": "game", "clients": self.paths[:2]},
                    {"protocol": "dwc", "label": "game", "clients": self.paths[2:]},
                ],
            }
        )
        self.leases = Mock()
        self.leases.send.side_effect = lambda cmd: LeaseResult(
            durations={cmd.sessions[0]: 60}, capacity=2
        )

    async def test_disconnect_during_idle_does_not_start_a_ping(self):
        from unittest.mock import AsyncMock

        from frontends.relay.quic.transport import keep_alive

        tunnel = Mock(established=True, wait_closed=AsyncMock(), ping=AsyncMock())
        await asyncio.wait_for(keep_alive(tunnel), timeout=1)
        tunnel.ping.assert_not_called()

    def test_reject_duplicate_keys(self):
        self.paths[3].write_text(self.paths[0].read_text())
        with self.assertRaises(ValueError):
            provision(self.settings)

    def test_unrecognized_key_cannot_claim_a_seat(self):
        rooms, seats = provision(self.settings)
        tunnel = Mock(seats=seats, room=None)
        ServerTunnel.control(tunnel, wire.HELLO, bytes(32))
        tunnel.close.assert_called_once()
        self.assertTrue(all(not room.members for room in rooms))

    async def test_expiry_and_replacement(self):
        rooms, seats = provision(self.settings)
        room = rooms[0]
        await room.refresh(self.leases)
        first, second = (object.__new__(ServerTunnel) for _ in range(2))
        for peer in (first, second):
            peer.seats = seats
            peer.send_frame = Mock()
            peer.close = Mock()
            peer.control(wire.HELLO, bytes.fromhex(self.paths[0].read_text()))
        first.detach()
        self.assertFalse(first.authorized())
        self.assertTrue(second.authorized())
        room.expires = monotonic() - 1
        self.assertFalse(second.authorized())
        self.leases.send.side_effect = lambda cmd: LeaseResult()
        with self.assertRaises(RuntimeError):
            await room.refresh(self.leases)

    async def test_real_tunnels_keep_same_label_rooms_separate(self):
        settings = self.settings.model_copy(update={"port": 0})
        async with running(settings, self.leases) as (server, rooms):
            assert server._transport is not None
            port = server._transport.get_extra_info("sockname")[1]
            tasks = []
            adapters = []
            queues = []
            try:
                for path in self.paths:
                    args = Player(
                        version=2,
                        server="127.0.0.1",
                        port=port,
                        local_port=5000,
                        game_port=5001,
                        client_key=path,
                    )
                    adapter = Adapter()
                    queue = asyncio.Queue()
                    adapter.connection_made(Mock(sendto=queue.put_nowait))
                    adapters.append(adapter)
                    queues.append(queue)
                    tasks.append(
                        asyncio.create_task(
                            reconnect(args, adapter, PlayerTunnel, wire.ALPN)
                        )
                    )
                async with asyncio.timeout(5):
                    while any(a.tunnel is None for a in adapters):
                        await asyncio.sleep(0.01)
                    data = bytes(range(256)) * 9
                    adapters[0].datagram_received(data, None)
                    adapters[2].datagram_received(b"other", None)
                    self.assertEqual(await queues[1].get(), data)
                    self.assertEqual(await queues[3].get(), b"other")
                    await asyncio.sleep(0.1)
                    self.assertTrue(all(q.empty() for q in queues))
            finally:
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
        self.leases.release.assert_called_once_with([r.id for r in rooms])
