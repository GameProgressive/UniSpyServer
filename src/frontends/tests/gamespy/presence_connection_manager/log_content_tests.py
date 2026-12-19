import unittest
from unittest.mock import Mock

from frontends.gamespy.protocols.presence_connection_manager.applications.client import (
    Client,
)
from frontends.library.abstractions.log_content import fields, packet


class TrafficLogTests(unittest.TestCase):
    def test_login(self):
        client = Client.__new__(Client)
        client.logger = Mock()
        client.is_log_raw = False
        client._log_prefix = "[test]"
        client.log_network_receving(
            b"\\login\\\\uniquenick\\demo\\response\\secret\\id\\1\\final\\"
        )
        client.logger.info.assert_called_once_with(
            "[test]                  [recv]      : \\login\\\\uniquenick\\demo\\response\\<redacted>\\id\\1\\final\\"
        )

    def test_reply(self):
        reply = b"\\nur\\userid\\42\\id\\1\\final\\"
        self.assertEqual(packet(reply), reply.decode())
        self.assertNotIn("secret", packet(b"\\lc\\2\\sesskey\\secret\\final\\"))

    def test_backend(self):
        text = fields(
            {
                "data": {
                    "profile_id": 7,
                    "password": "secret",
                    "raw_request": "secret",
                    "token": "secret",
                }
            }
        )
        self.assertIn('"profile_id": 7', text)
        self.assertNotIn("secret", text)
