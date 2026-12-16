import unittest
from unittest.mock import patch

from .mock_objects import create_client

PING = bytes.fromhex("fdfc1e666ab203070000029ac0a801676cfd0000")


class HandlerTests(unittest.TestCase):
    def setUp(self):
        self.a = create_client(("127.0.0.1", 1234))
        self.b = create_client(("127.0.0.1", 1235))
        self.listener = self.a.listener
        self.addCleanup(self.listener.cleanup, close=True)

    def test_ping(self):
        self.a.on_received(PING)
        self.b.on_received(PING)
        self.assertEqual(len(self.listener.sessions), 1)
        self.assertIs(self.listener.peer(self.a), self.b)
        duplicate = create_client(("127.0.0.1", 1234))
        duplicate.on_received(PING)
        with patch.object(self.b.connection, "send") as send:
            duplicate.on_received(b"abc")
            send.assert_called_once_with(b"abc")
        third = create_client(("127.0.0.1", 1236))
        third.on_received(PING)
        self.assertIsNone(third.info.cookie)

    def test_expire_multiple_waiting_and_active_pair(self):
        with patch(
            "frontends.gamespy.protocols.game_traffic_relay.applications.connection.monotonic"
        ) as clock:
            clock.return_value = 0
            self.a.on_received(PING)
            self.b.on_received(PING)
            for n in [1, 2]:
                create_client(("127.0.0.1", 2000 + n)).on_received(
                    PING[:8] + n.to_bytes(4) + PING[12:]
                )
            clock.return_value = 25
            self.b.on_received(b"game")
            clock.return_value = 31
            self.assertEqual(self.listener.cleanup(), 2)
            clock.return_value = 56
            self.assertEqual(self.listener.cleanup(), 0)
            self.assertFalse(self.listener.sessions)
