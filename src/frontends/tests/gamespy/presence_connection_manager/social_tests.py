import unittest
from unittest.mock import Mock, patch

from core.contracts.presence_connection_manager.enums import LoginStatus
from core.contracts.presence_connection_manager.social import SocialResult
from frontends.gamespy.protocols.presence_connection_manager.applications.client import (
    Client,
    ClientInfo,
)
from frontends.gamespy.protocols.presence_connection_manager.applications.handlers import (
    SocialHandler,
)
from frontends.gamespy.protocols.presence_connection_manager.applications.switcher import (
    Switcher,
)


class SocialPacketTests(unittest.TestCase):
    def test_social_packets(self):
        client = Client.__new__(Client)
        connection = Mock()
        client.connection = connection
        client.is_log_raw = False
        client.crypto = None
        client.logger = Mock()
        client._log_prefix = "[test]"
        client.info = ClientInfo()
        client.info.profile_id = 7
        client.info.namespace_id = 1
        client.info.login_status = LoginStatus.COMPLETED
        client.info.proof_verified = True
        peer = Mock(spec=Client)
        peer.connection = Mock()
        peer.info = ClientInfo()
        peer.info.profile_id = 8
        peer.info.namespace_id = 1
        peer.info.login_status = LoginStatus.COMPLETED
        peer.info.proof_verified = True

        def run(wire, **kwargs):
            switcher = Switcher(client, wire + "\\final\\")
            switcher._process_raw_request()
            handler = switcher._create_cmd_handlers(*switcher._requests[0])
            assert isinstance(handler, SocialHandler)
            handler._result = SocialResult(operation_id=42, **kwargs)
            handler._response_construct()

        run(r"\quiet\4", quiet_flags=4)
        self.assertEqual(client.info.quiet_flags, 4)
        with patch.object(Client, "client_pool", {"peer": peer}):
            peer.info.quiet_flags = 4
            run(r"\revoke\\profileid\8", recipients=[8], kind=6)
            peer.connection.send.assert_not_called()
            peer.info.quiet_flags = 0
            run(r"\revoke\\profileid\8", recipients=[8], kind=6)
            self.assertIn(b"\\bm\\6\\f\\7\\", peer.connection.send.call_args.args[0])
        run(r"\delprofile\\id\42")
        connection.send.assert_called_once_with(b"\\dpr\\1\\id\\42\\final\\")
        connection.disconnect.assert_called_once()
