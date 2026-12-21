"""Install requirements-relay.txt before running this optional suite."""

import unittest
from unittest.mock import Mock, patch

from frontends.gamespy.protocols.quic_relay.applications.adapter import Adapter, Game
from frontends.gamespy.protocols.quic_relay.applications.server import Server
from frontends.gamespy.protocols.quic_relay.contracts.requests import nat_role
from frontends.gamespy.protocols.quic_relay.contracts.responses import fragments
from frontends.gamespy.protocols.quic_relay.contracts.wire import (
    FRAGMENT,
    GAME,
    HELLO,
    MAGIC,
    NAT,
)
from frontends.library.network.quic.fragmentation import Reassembly


class RelayTests(unittest.TestCase):
    def test_report_port_type_is_not_role(self):
        report = MAGIC + b"\x03\r\x00\x00\x02\x9b\x00\x01\x01" + bytes(58)
        self.assertEqual(nat_role(report), (667, 1))
        self.assertIsNone(nat_role(report[:12]))
        self.assertIsNone(nat_role(bytes(len(report))))

    def test_reordering_and_loss(self):
        rx = Reassembly()
        value = bytes(range(256)) * 8
        (kind, first), (_, last) = list(fragments(8, value))
        self.assertEqual(kind, FRAGMENT)
        self.assertIsNone(rx.add(last))
        self.assertIsNone(rx.add(last))
        self.assertIsNone(rx.add(next(fragments(9, value))[1]))
        self.assertEqual(rx.add(first), value)
        self.assertEqual(list(fragments(10, b"x")), [(GAME, b"x")])

    def test_large_packet_and_expiry(self):
        rx = Reassembly()
        packet = bytes(65507)
        result = None
        with patch(
            "frontends.library.network.quic.fragmentation.time.monotonic",
            return_value=0,
        ):
            for _, part in fragments(1, packet):
                result = rx.add(part)
            self.assertEqual(result, packet)
            rx.add(next(fragments(2, packet))[1])
        with patch(
            "frontends.library.network.quic.fragmentation.time.monotonic",
            return_value=1,
        ):
            self.assertIsNone(rx.add(list(fragments(2, packet))[-1][1]))
            self.assertIsNone(rx.pending[2][1][0])
        self.assertEqual(list(fragments(3, bytes(65508))), [])

    def test_unregistered_peer_cannot_forward(self):
        server = Mock(identity=None, keys=set())
        Server.receive(server, HELLO, (0, 0), bytes(32))
        server.close.assert_called_once()
        Server.receive(server, GAME, (667, 0), b"abc")
        server.send.assert_not_called()

    def test_authenticated_client_lifetime(self):
        from aioquic.quic.events import ConnectionTerminated

        from frontends.gamespy.protocols.quic_relay.applications.client import (
            RelayClient,
        )
        from frontends.gamespy.protocols.quic_relay.contracts.wire import READY

        peer = Mock(
            identity=None,
            client=None,
            keys={b"x" * 32},
            legs={},
            queries=set(),
            epoch=b"epoch",
        )
        peer._quic._network_paths = [Mock(addr=("127.0.0.1", 43001))]
        Server.receive(peer, HELLO, (0, 0), b"x" * 32)
        self.assertIsInstance(peer.client, RelayClient)
        self.assertIs(RelayClient.pool["127.0.0.1:43001"], peer.client)
        peer.send.assert_called_once_with(READY, (0, 0), b"epoch")
        with patch(
            "frontends.gamespy.protocols.quic_relay.applications.tunnel.Tunnel.quic_event_received"
        ):
            server = object.__new__(Server)
            server.client = peer.client
            server.legs = {}
            server.queries = set()
            server.quic_event_received(
                ConnectionTerminated(error_code=0, frame_type=None, reason_phrase="")
            )
        self.assertNotIn("127.0.0.1:43001", RelayClient.pool)

    def test_wrong_connection_cannot_send(self):
        server = Mock(identity=b"client")
        peer = Mock()
        from frontends.gamespy.protocols.quic_relay.applications.client import (
            RelayClient,
        )
        from frontends.library.network.relay.session import open_client

        server.client = open_client(RelayClient, "Relay", ("127.0.0.1", 1234), Mock())
        server.client.server = server
        server.legs = {(12, 0): Mock(peer=Mock()), (12, 1): Mock(peer=peer)}
        with patch(
            "frontends.gamespy.protocols.quic_relay.applications.server.asyncio.get_running_loop"
        ):
            Server.receive(server, GAME, (12, 0), b"x")
        peer.send.assert_not_called()

    def test_connect_only_advertises_loopback(self):
        adapter = Adapter("127.0.0.2")
        adapter.transport = Mock()
        with patch(
            "frontends.gamespy.protocols.quic_relay.applications.adapter.asyncio.get_running_loop"
        ):
            game = Game(adapter, (667, 1))
            game.sources[1] = ("127.0.0.1", 4321)
            game.transport = Mock()
            game.transport.get_extra_info.return_value = ("127.0.0.2", 12345)
            prefix = MAGIC + b"\x03\x05\x00\x00\x02\x9b"
            game.deliver(NAT, prefix + b"\xc0\x00\x02\x01\xab\xcd\x01\x00")
            adapter.transport.sendto.assert_called_once_with(
                prefix + b"\x7f\x00\x00\x0209\x01\x00", game.sources[1]
            )


class TransportTests(unittest.TestCase):
    def test_v1_wire_layout(self):
        from frontends.gamespy.protocols.quic_relay.contracts.requests import parse
        from frontends.gamespy.protocols.quic_relay.contracts.responses import encode

        packet = b"\x03\x01\x02\x03\x04\x01" + b"data"
        command = (GAME, (0x01020304, 1), b"data")
        self.assertEqual(encode(*command), packet)
        self.assertEqual(parse(packet), command)
        for bad in (packet[:5], packet[:5] + b"\x02", packet[:6] + bytes(1101)):
            self.assertIsNone(parse(bad))

    def test_generic_tunnel_negotiation_and_congestion(self):
        from aioquic.quic.events import DatagramFrameReceived, HandshakeCompleted

        from frontends.library.network.quic.tunnel import DatagramTunnel

        tunnel = Mock(alpn="sample/1", established=False)

        def negotiate(name):
            DatagramTunnel.quic_event_received(
                tunnel,
                Mock(spec=HandshakeCompleted, alpn_protocol=name),
            )
            DatagramTunnel.quic_event_received(
                tunnel, DatagramFrameReceived(data=b"raw")
            )

        negotiate("other/1")
        tunnel.receive_frame.assert_not_called()
        negotiate("sample/1")
        tunnel.receive_frame.assert_called_once_with(b"raw")
        tunnel._quic.get_datagram_frame_capacity.return_value = 3
        tunnel._quic._datagrams_pending = [None] * 256
        DatagramTunnel.send_frame(tunnel, b"raw")
        tunnel._quic._datagrams_pending = []
        DatagramTunnel.send_frame(tunnel, b"long")
        tunnel._quic.send_datagram_frame.assert_not_called()
        DatagramTunnel.send_frame(tunnel, b"raw")
        tunnel._quic.send_datagram_frame.assert_called_once_with(b"raw")
        tunnel.transmit.assert_called_once()

    def test_udp_queue_limit_and_order(self):
        from frontends.library.network.relay.forwarder import UdpForwarder

        forwarder = UdpForwarder()
        packets = [bytes([i]) for i in range(10)]
        for packet in packets:
            forwarder.control(packet)
        transport = Mock()
        forwarder.connection_made(transport)
        forwarder.control(b"next")
        self.assertEqual(
            [call.args[0] for call in transport.sendto.call_args_list],
            packets[:8] + [b"next"],
        )
        self.assertFalse(forwarder.pending)

    def test_forward_only_to_attached_pair(self):
        from frontends.gamespy.protocols.quic_relay.applications.client import (
            RelayClient,
        )
        from frontends.library.network.relay.session import open_client

        server = Mock()
        client = open_client(RelayClient, "Relay", ("127.0.0.1", 4321), Mock())
        client.server = server
        source = Mock(peer=server, ready=True)
        target = Mock(role=(12, 1), ready=False)
        server.legs = {(12, 0): source, (12, 1): target}
        with patch(
            "frontends.gamespy.protocols.quic_relay.abstractions.handler.asyncio.get_running_loop"
        ) as loop:
            loop.return_value.time.return_value = 42
            client.receive(GAME, (12, 0), b"early")
            target.ready = True
            client.receive(FRAGMENT, (12, 0), b"part")
            source.peer = None
            client.receive(GAME, (12, 0), b"stale")
        target.peer.send.assert_called_once_with(FRAGMENT, (12, 1), b"part")
        self.assertEqual(target.last, 42)
