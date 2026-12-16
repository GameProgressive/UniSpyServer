import unittest
from uuid import uuid4

from backends.protocols.gamespy.chat.requests import NickRequest as BackendNick
from core.contracts.base import ClientInfo
from core.contracts.chat.requests import NickRequest
from frontends.gamespy.protocols.chat.contracts.requests import NickRequest as Parser


class SharedContracts(unittest.TestCase):
    def test_backend_uses_plain_model(self):
        parsed = Parser.gs_parse("NICK *")
        info = ClientInfo(server_id=uuid4(), client_ip="127.0.0.1", client_port=1234)
        envelope = BackendNick.model_validate_json(
            BackendNick(info=info, data=parsed).model_dump_json()
        )
        self.assertIs(type(envelope.data), NickRequest)
        self.assertEqual(envelope.data.model_dump(), parsed.model_dump())
        self.assertEqual(envelope.data.nick_name, "*")
        self.assertFalse(hasattr(NickRequest, "gs_parse"))
