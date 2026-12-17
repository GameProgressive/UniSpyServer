import unittest

from pydantic import ValidationError

from core.contracts.chat.exceptions import NickNameInUseException as NickConflict
from core.contracts.chat.requests import NickRequest
from core.contracts.chat.results import NickResult
from core.contracts.nat_negotiation.requests import InitRequest
from frontends.gamespy.protocols.chat.aggregates.exceptions import (
    NickNameInUseException,
)
from frontends.gamespy.protocols.chat.contracts.requests import NickRequest as Parser
from frontends.gamespy.protocols.chat.contracts.results import (
    NickResult as FrontendResult,
)
from frontends.gamespy.protocols.nat_negotiation.contracts.requests import (
    InitRequest as NatParser,
)


class SharedContracts(unittest.TestCase):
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
