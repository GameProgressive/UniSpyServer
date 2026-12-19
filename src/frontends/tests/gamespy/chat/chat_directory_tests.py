from unittest import TestCase
from unittest.mock import Mock, call, patch

from frontends.gamespy.protocols.chat.applications.client import Client
from frontends.gamespy.protocols.chat.contracts.requests import (
    KickRequest,
    ListLimitRequest,
    ListRequest,
)


class ChatCommandTests(TestCase):
    def test_list_options_and_optional_reason(self):
        self.assertEqual(ListRequest.gs_parse("LIST ").filter, "*")
        request = ListLimitRequest.gs_parse("LISTLIMIT 3 K #Room*")
        self.assertEqual(request.max_number_of_channels, 3)
        self.assertEqual(request.filter, "#Room*")
        self.assertTrue(request.include_channel_keys)
        self.assertEqual(KickRequest.gs_parse("KICK #room B").reason, "Kicked")
        self.assertEqual(KickRequest.gs_parse("KICK #room B :a :b").reason, "a :b")

    def test_quit_still_logs_disconnect(self):
        client = Client.__new__(Client)
        client.connection = Mock(ip_endpoint="127.0.0.1:80")
        client._log_prefix = "[127.0.0.1:80]"
        client.logger = Mock()
        client.quit_received = True
        with patch.dict(Client.pool, clear=True):
            client.on_connected()
            client.on_disconnected()
            self.assertFalse(Client.pool)
        self.assertEqual(
            client.logger.debug.call_args_list,
            [
                call("[127.0.0.1:80]          [connect]"),
                call("[127.0.0.1:80]          [disconnect]"),
            ],
        )
