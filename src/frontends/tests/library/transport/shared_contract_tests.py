"""Ensure service boundaries preserve wire data and shared type identity."""

import unittest
from uuid import uuid4

from pydantic import ValidationError

from backends.protocols.gamespy.chat.requests import NickRequest as BackendNick
from core.contracts.base import ClientInfo
from core.contracts.chat.exceptions import NickNameInUseException as NickConflict
from core.contracts.chat.requests import NickRequest
from core.contracts.chat.results import NickResult
from core.contracts.natneg.requests import InitRequest
from frontends.gamespy.protocols.chat.aggregates.exceptions import (
    NickNameInUseException,
)
from frontends.gamespy.protocols.chat.contracts.requests import NickRequest as Parser
from frontends.gamespy.protocols.chat.contracts.results import (
    NickResult as FrontendResult,
)
from frontends.gamespy.protocols.natneg.contracts.requests import (
    InitRequest as NatParser,
)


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

    def test_shared_validation(self):
        with self.assertRaises(ValidationError):
            NickRequest.model_validate(
                {**Parser.gs_parse("NICK sdkuser").model_dump(), "nick_name": "bad#"}
            )

    def test_only_frontend_builds_errors(self):
        self.assertTrue(issubclass(NickNameInUseException, NickConflict))
        self.assertFalse(hasattr(NickConflict, "build"))
        error = NickNameInUseException("old", "new", "Nickname in use")
        error.build()
        self.assertIn("old new", str(error.sending_buffer))

    def test_shared_results_and_binary_contract(self):
        self.assertIs(FrontendResult, NickResult)
        self.assertTrue(issubclass(NatParser, InitRequest))
        self.assertFalse(hasattr(InitRequest, "gs_parse"))
