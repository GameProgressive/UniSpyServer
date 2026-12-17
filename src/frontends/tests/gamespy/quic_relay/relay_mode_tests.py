"""Configuration, QUIC-only policy, automatic path selection and QR routing."""

from core.settings import runtime_options
import secrets
import unittest
from unittest.mock import Mock, patch

from pydantic import ValidationError

from core.contracts.gamespy.quic_relay.settings import Player, Relay, load
from core.contracts.gamespy.quic_relay.wire import AVAILABLE, GAME, PATH
from frontends.gamespy.protocols.quic_relay.applications.adapter import Adapter, Game
from frontends.gamespy.protocols.quic_relay.applications.path import Identity, PeerPath
from frontends.gamespy.protocols.quic_relay.applications.player import PlayerTunnel
from frontends.gamespy.protocols.quic_relay.applications.server import Server


class ModeTests(unittest.TestCase):
    def test_settings(self):
        with patch.dict(runtime_options, {}, clear=True):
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

    def paths(self, wrong_cert=False):
        identity = Identity()
        key = secrets.token_bytes(32)
        der = identity.der
        if wrong_cert:
            der = der[:-1] + bytes([der[-1] ^ 1])
        return (
            PeerPath((1, 0), bytes.fromhex("7f000001abcd") + key + der, identity),
            PeerPath((1, 1), bytes.fromhex("7f000001abcd") + key, identity),
        )

    def connect_pair(self, wrong_cert=False):
        a, b = self.paths(wrong_cert)
        out_a, out_b = [], []
        ta, tb = Mock(), Mock()
        ta.sendto.side_effect = lambda data, addr: out_a.append(data)
        tb.sendto.side_effect = lambda data, addr: out_b.append(data)
        for _ in range(12):
            a.probe(ta)
            b.probe(tb)
            while out_a:
                b.accept(out_a.pop(0), b.addr, tb, Mock())
            while out_b:
                a.accept(out_b.pop(0), a.addr, ta, Mock())
            if a.active() and b.active():
                break
        return a, b, ta, tb, out_a, out_b

    def test_wrong_certificate(self):
        a, b, *_ = self.connect_pair(wrong_cert=True)
        self.assertFalse(a.active() or b.active())

    def test_peer_integrity_and_replay(self):
        a, b, ta, tb, out_a, out_b = self.connect_pair()
        self.assertTrue(a.active() and b.active())
        for src, dst, transport, receiver, out in (
            (a, b, ta, tb, out_a),
            (b, a, tb, ta, out_b),
        ):
            out.clear()
            deliver = Mock()
            self.assertTrue(src.send(transport, GAME, b"test"))
            packet = out[-1]
            altered = packet[:-1] + bytes([packet[-1] ^ 1])
            self.assertFalse(dst.accept(packet, ("127.0.0.1", 7777), receiver, deliver))
            for data in (altered, packet, packet):
                dst.accept(data, dst.addr, receiver, deliver)
            deliver.assert_called_once_with(GAME, b"test")

    def test_probe_then_fallback(self):
        a, b, *_ = self.connect_pair()
        self.assertTrue(a.active())
        with patch(
            "frontends.gamespy.protocols.quic_relay.applications.adapter.asyncio.get_running_loop"
        ):
            game = Game(Mock(), (1, 0))
            game.task = Mock()
            self.addCleanup(game.close)
            game.path = a
            game.sources[1] = a.addr
            game.datagram_received(b"first", a.addr)
            game.adapter.tunnel.send_peer.assert_called_once()
            a.valid_until = 0
            game.datagram_received(b"second", a.addr)
            game.adapter.tunnel.send.assert_called_once_with(GAME, game.role, b"second")
            b.lease = 0
            self.assertFalse(b.active())

    def test_qr_uses_same_tunnel_once(self):
        adapter = Adapter("127.0.0.1")
        adapter.tunnel = Mock()
        qr = adapter.qr
        qr.transport = Mock()
        addr = ("127.0.0.1", 7777)
        data = bytes.fromhex("0900000000") + b"gmtest\0"
        reply = bytes.fromhex("fefd0900000000")
        with patch(
            "frontends.gamespy.protocols.quic_relay.applications.adapter.asyncio.get_running_loop"
        ) as loop:
            loop.return_value.time.return_value = 10
            qr.datagram_received(data, addr)
            kind, role, packet = adapter.tunnel.send.call_args.args
            self.assertEqual((kind, packet), (AVAILABLE, data))
            qr.reply(role, reply)
            qr.reply(role, reply)
            qr.transport.sendto.assert_called_once_with(reply, addr)


class LoopbackTests(unittest.IsolatedAsyncioTestCase):
    async def test_direct_udp_socket_pair_and_recovery(self):
        import asyncio
        import socket
        import time
        from types import SimpleNamespace

        from frontends.gamespy.protocols.quic_relay.applications.path import Identity

        loop = asyncio.get_running_loop()
        sockets = [
            self.enterContext(socket.socket(socket.AF_INET, socket.SOCK_DGRAM))
            for _ in range(2)
        ]
        for sock in sockets:
            sock.bind(("127.0.0.1", 0))
            sock.setblocking(False)
        key = secrets.token_bytes(32)
        identity = Identity()
        deliveries = [[], []]
        paths = []
        for index in range(2):
            host, port = sockets[1 - index].getsockname()
            offer = (
                socket.inet_aton(host)
                + port.to_bytes(2, "big")
                + key
                + (identity.der if not index else b"")
            )
            paths.append(PeerPath((123, index), offer, identity))

        async def pump(until):
            limit = loop.time() + 3
            while not until():
                self.assertLess(loop.time(), limit)
                for i, path in enumerate(paths):
                    path.probe(sockets[i])
                    while True:
                        try:
                            packet, addr = sockets[i].recvfrom(4096)
                        except BlockingIOError:
                            break
                        path.accept(
                            packet,
                            addr,
                            sockets[i],
                            lambda k, p: deliveries[i].append((k, p)),
                        )
                await asyncio.sleep(0.005)

        await pump(lambda: all(p.active() for p in paths))
        for i, path in enumerate(paths):
            self.assertTrue(path.send(sockets[i], GAME, bytes([i]) * 1024))
        await pump(lambda: all(deliveries))
        for i in range(2):
            self.assertEqual(deliveries[i], [(GAME, bytes([1 - i]) * 1024)])
        game = Game(SimpleNamespace(tunnel=Mock()), (123, 0))
        game.task = Mock()
        self.addCleanup(game.close)
        game.path = paths[0]
        game.sources[0] = paths[0].addr
        clock = time.monotonic()
        with patch(
            "frontends.gamespy.protocols.quic_relay.applications.path.time",
            monotonic=lambda: clock + 4,
        ):
            game.datagram_received(b"fallback", game.sources[0])
            game.adapter.tunnel.send.assert_called_once_with(
                GAME, game.role, b"fallback"
            )
            game.adapter.tunnel.send_peer.assert_not_called()
        for path in paths:
            path.valid_until = 0
            path.next_probe = 0
        await pump(lambda: all(p.active() for p in paths))
