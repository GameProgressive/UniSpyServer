from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import Mock, patch

from backends.protocols.gamespy.server_browser.v2 import handlers


class FullInfoTests(TestCase):
    def check_result(self, servers, expected_keys):
        handler = object.__new__(handlers.ServerFullInfoListHandler)
        handler._request = SimpleNamespace(info=SimpleNamespace(client_ip="127.0.0.1"))
        handler._secret_key = "test"
        handler._caches = servers
        with patch.object(handlers, "ServerFullInfoListResult") as result:
            handler._result_construct()
            result.assert_called_once_with(
                client_remote_ip="127.0.0.1",
                game_secret_key="test",
                servers_info=servers,
                keys=expected_keys,
            )

    def test_no_online_servers(self):
        self.check_result([], [])

    def test_preserves_field_order(self):
        server = Mock(spec=handlers.GameServerInfo)
        server.data = {"hostname": "test", "mapname": "arena"}
        self.check_result([server], ["hostname", "mapname"])
