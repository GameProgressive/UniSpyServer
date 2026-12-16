import socket
import unittest
from unittest.mock import Mock

from frontends.gamespy.protocols.natneg.applications.relay import RelayPorts


class PortTests(unittest.TestCase):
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
