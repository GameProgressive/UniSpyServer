"""Configuration, QUIC-only policy, automatic path selection and QR routing."""

import os
import secrets
import unittest
from unittest.mock import Mock, patch

from pydantic import ValidationError

from core.contracts.gamespy.relay.settings import Player, Relay, load
from core.contracts.gamespy.relay.wire import AVAILABLE, GAME, PATH
from frontends.gamespy.protocols.relay.applications.adapter import Adapter, Game
from frontends.gamespy.protocols.relay.applications.path import PeerPath
from frontends.gamespy.protocols.relay.applications.player import PlayerTunnel
from frontends.gamespy.protocols.relay.applications.server import Server


class ModeTests(unittest.TestCase):
    def test_settings(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertEqual(load(Player).mode, "direct")
        for schema in (Player, Relay):
            for mode in ("auto", "relay", "misspelled"):
                with self.assertRaises(ValidationError):
                    schema.model_validate({"mode": mode})

    def test_no_delivery_without_tunnel(self):
        adapter = Adapter("127.0.0.1")
        adapter.transport = Mock()
        adapter.datagram_received(
            bytes.fromhex("fdfc1e666ab203000000029b010000000000000000"),
            ("127.0.0.1", 7777),
        )
        self.assertEqual(adapter.games, {})
        adapter.transport.sendto.assert_not_called()

    def test_relay_rejects_path_offer(self):
        adapter = Adapter("127.0.0.1")
        tunnel = Mock(adapter=adapter)
        adapter.tunnel = tunnel
        game = Mock(path=None)
        adapter.games[(1, 1)] = game
        PlayerTunnel.receive(tunnel, PATH, (1, 1), bytes(70))
        self.assertIsNone(game.path)

    def test_relay_peer_never_advertised(self):
        server = Mock(generation=b"a")
        other = Mock(consent=None, peer=Mock(generation=b"b"))
        Server.offer_path(server, (1, 1), Mock(consent=b"a"), other)
        server.send.assert_not_called()
        other.peer.send.assert_not_called()

    def test_peer_integrity_and_replay(self):
        a, b = self.paths()
        deliver = Mock()
        packet = a.packet(GAME, b"test")
        altered = packet[:-1] + bytes([packet[-1] ^ 1])
        for data in (altered, packet, packet):
            b.accept(data, b.addr, Mock(), deliver)
        deliver.assert_called_once_with(GAME, b"test")

    def paths(self):
        endpoint = bytes.fromhex("7f000001abcd")
        k1, k2 = secrets.token_bytes(32), secrets.token_bytes(32)
        return (
            PeerPath((1, 0), endpoint + k1 + k2),
            PeerPath((1, 1), endpoint + k2 + k1),
        )

    def test_probe_then_fallback(self):
        a, b = self.paths()
        udp = Mock()
        with patch(
            "frontends.gamespy.protocols.relay.applications.path.time.monotonic",
            return_value=10,
        ) as now:
            a.probe(udp)
            self.assertFalse(a.active())
            b.accept(udp.sendto.call_args.args[0], b.addr, udp, Mock())
            a.accept(udp.sendto.call_args.args[0], a.addr, udp, Mock())
            self.assertTrue(a.active())
            with patch(
                "frontends.gamespy.protocols.relay.applications.adapter.asyncio.get_running_loop"
            ):
                game = Game(Mock(), (42, 0))
                game.task = Mock()
                self.addCleanup(game.close)
                game.path = a
                game.sources[1] = a.addr
                game.datagram_received(b"first", a.addr)
                game.adapter.tunnel.send_peer.assert_called_once()
                now.return_value = 14
                Game.datagram_received(game, b"second", a.addr)
                game.adapter.tunnel.send.assert_called_once_with(
                    GAME, game.role, b"second"
                )

    def test_qr_uses_same_tunnel_once(self):
        adapter = Adapter("127.0.0.1")
        adapter.tunnel = Mock()
        qr = adapter.qr
        qr.transport = Mock()
        addr = ("127.0.0.1", 7777)
        data = bytes.fromhex("0900000000") + b"gmtest\0"
        reply = bytes.fromhex("fefd0900000000")
        with patch(
            "frontends.gamespy.protocols.relay.applications.adapter.asyncio.get_running_loop"
        ) as loop:
            loop.return_value.time.return_value = 10
            qr.datagram_received(data, addr)
            kind, role, packet = adapter.tunnel.send.call_args.args
            self.assertEqual((kind, packet), (AVAILABLE, data))
            qr.reply(role, reply)
            qr.reply(role, reply)
            qr.transport.sendto.assert_called_once_with(reply, addr)
