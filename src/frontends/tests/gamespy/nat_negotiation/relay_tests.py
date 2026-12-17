import select
import socket
import unittest
from unittest.mock import Mock, patch

from frontends.gamespy.protocols.nat_negotiation.applications.relay import RelayPorts


class PortTests(unittest.TestCase):
    def setUp(self):
        from core.contracts.relay_requests import LeaseResult
        from frontends.gamespy.protocols.nat_negotiation.leases import LeaseClient

        self.lease = self.enterContext(patch.object(LeaseClient, "send"))
        self.lease.side_effect = lambda command: LeaseResult(
            capacity=2, durations={key: 30 for key in command.sessions}
        )

    def test_refused_binding_leaves_no_routes(self):
        main = self.endpoint()
        ports = RelayPorts(Mock(socket=main), range(0, 1))
        self.addCleanup(ports.close)
        a, b, c = [self.endpoint().getsockname() for _ in range(3)]
        ports.reserve(1, (a, b))
        self.lease.side_effect = OSError("unavailable")
        with self.assertRaises(OSError):
            ports.reserve(2, (a, c))
        self.assertEqual(len(ports.sessions), 1)
        self.assertFalse(ports.extra)
        self.assertEqual(ports.reserve(1, (b, a)), main.getsockname()[1])

    def endpoint(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.addCleanup(sock.close)
        sock.bind(("127.0.0.1", 0))
        sock.settimeout(1)
        return sock

    def test_cookie_reservations(self):
        main = self.endpoint()
        ports = RelayPorts(Mock(socket=main), range(0, 1))
        self.addCleanup(ports.close)
        a, b, c = [self.endpoint().getsockname() for _ in range(3)]
        self.assertEqual(ports.reserve(1, (a, b)), main.getsockname()[1])
        second = ports.reserve(2, (a, c))
        self.assertNotEqual(second, main.getsockname()[1])
        self.assertEqual(ports.reserve(2, (c, a)), second)
        with self.assertRaises(OSError):
            ports.reserve(2, (b, c))
        ports.expire(float("inf"))
        self.assertFalse(ports.routes)
        self.assertEqual(ports.reserve(3, (a, c)), main.getsockname()[1])

    def test_exhaustion_preserves_active_route(self):
        main = self.endpoint()
        occupied = self.endpoint()
        only = occupied.getsockname()[1]
        ports = RelayPorts(Mock(socket=main), range(only, only + 1))
        self.addCleanup(ports.close)
        a, b, c = [self.endpoint().getsockname() for _ in range(3)]
        first = ports.reserve(1, (a, b))
        with self.assertRaises(OSError):
            ports.reserve(2, (a, c))
        self.assertEqual(ports.reserve(1, (b, a)), first)
        self.assertNotIn(2, ports.rooms)

    def test_same_game_socket_two_bidirectional_pairs(self):
        from core.configs import CONFIG
        from core.listener import LogWriter
        from frontends.library.abstractions.connections import ServerParams
        from frontends.gamespy.protocols.nat_negotiation.applications.client import (
            Client,
        )
        from frontends.gamespy.protocols.nat_negotiation.applications.server_launcher import (
            Network,
        )

        config = CONFIG.servers["NatNegotiation"].model_copy(
            update={"listening_address": "127.0.0.1", "listening_port": 0}
        )
        net = Network(ServerParams(config, Client, LogWriter(Mock())))
        self.addCleanup(net.stop)
        net.start()
        a, b, c, outsider = [self.endpoint() for _ in range(4)]
        host, main = net.ports.main.getsockname()

        def negotiate(cookie, peer):
            from frontends.library.network.backend_client import backend

            reply = {
                "result": {
                    "cookie": cookie,
                    "version": 3,
                    "status": 0,
                    "ip": "0.0.0.0",
                    "port": 0,
                    "relay_peers": [list(a.getsockname()), list(peer.getsockname())],
                    "is_both_client_ready": True,
                }
            }
            with (
                patch.object(backend, "post_json", return_value=(200, reply)),
                patch.dict(
                    "core.settings.runtime_options", UNISPY_NATNEG_PUBLIC_IP=host
                ),
            ):
                request = (
                    bytes.fromhex("fdfc1e666ab20305") + cookie.to_bytes(4) + bytes(3)
                )
                a.sendto(request, (host, main))
                connect, source = a.recvfrom(1024)
                self.assertEqual(source, (host, main))
                self.assertEqual(connect[:12], request[:12])
                self.assertEqual(connect[18:], b"\x01\x00")
                address = (
                    socket.inet_ntoa(connect[12:16]),
                    int.from_bytes(connect[16:18]),
                )
                self.assertEqual(address[0], host)
            ping = bytes.fromhex("fdfc1e666ab20307") + cookie.to_bytes(4) + bytes(8)
            outsider.sendto(ping, address)
            peer.sendto(ping, address)
            a.sendto(ping, address)

            ready, _, _ = select.select([a, peer], [], [], 1)
            self.assertTrue(ready)
            self.assertEqual(ready[0].recvfrom(1024), (ping, address))
            return address

        first = negotiate(1, b)
        second = negotiate(2, c)
        self.assertEqual(first[1], main)
        self.assertNotEqual(first, second)
        outsider.sendto(b"spoof", second)
        a.sendto(bytes.fromhex("fdfc1e666ab20307") + bytes(12), second)
        a.sendto(b"for B", first)
        a.sendto(b"for C", second)
        self.assertEqual(b.recvfrom(1024), (b"for B", first))
        self.assertEqual(c.recvfrom(1024), (b"for C", second))
        b.sendto(b"from B", first)
        c.sendto(b"from C", second)
        self.assertEqual(
            {a.recvfrom(1024) for _ in range(2)},
            {(b"from B", first), (b"from C", second)},
        )
