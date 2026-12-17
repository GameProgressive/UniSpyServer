import json
import unittest
from unittest.mock import Mock, patch

from backends.routers.home import unispy_exception_handler
from core.configs import CONFIG
from core.contracts.chat import exceptions as chat
from core.contracts.presence_search_player import exceptions as gp
from core.contracts.web_services.auth import exceptions as auth
from core.contracts.web_services.sake import exceptions as sake
from core.exceptions.general import UniSpyException
from frontends.gamespy.protocols.chat.abstractions.handler import (
    CmdHandlerBase as ChatHandler,
)
from frontends.gamespy.protocols.chat.aggregates import exceptions as irc
from frontends.gamespy.protocols.presence_connection_manager.abstractions.handler import (
    CmdHandlerBase as PCMHandler,
)
from frontends.gamespy.protocols.presence_search_player.abstractions.handler import (
    CmdHandlerBase as PSPHandler,
)
from frontends.gamespy.protocols.presence_search_player.aggregates import (
    exceptions as frontend,
)
from frontends.gamespy.protocols.web_services.modules.auth.aggregates import (
    exceptions as web,
)
from frontends.gamespy.protocols.web_services.modules.sake.aggregates import (
    exceptions as records,
)
from frontends.library.abstractions.contracts import ResponseBase
from frontends.library.abstractions.handler import CmdHandlerBase, backend


class ExceptionTests(unittest.TestCase):
    def transmit(
        self,
        error,
        handler_type: type[CmdHandlerBase] = PCMHandler,
        mapping=frontend.EXCEPTIONS,
    ):
        response = unispy_exception_handler(None, error)
        self.assertEqual(response.status_code, 450)
        payload = json.loads(bytes(response.body))
        self.assertEqual(payload["exception_data"], error.to_dict())
        handler = object.__new__(handler_type)
        client = Mock()
        client.info.nick_name = "player"
        handler._client = client
        handler._exceptions_mapping = mapping
        handler._temp_data = {}
        handler._run_command = handler._upload_data
        with (
            patch.object(CONFIG.unittest, "is_raise_except", False),
            patch.object(backend, "post_json", return_value=(450, payload)),
        ):
            handler.handle()
        client.connection.send.assert_not_called()
        client.send.assert_called_once()
        result = client.send.call_args.args[0]
        self.assertIs(type(result), mapping[type(error).__name__])
        result.build()
        return result.sending_buffer

    def test_password(self):
        error = gp.GPLoginBadPasswordException()
        vars(error)["internal"] = "private"
        self.assertEqual(error.to_dict(), {"message": error.message, "error_code": 260})
        self.assertEqual(
            self.transmit(error),
            r"\error\\err\260\fatal\\errmsg\Password provided is invalid.\final" + "\\",
        )

    def test_dynamic(self):
        error = gp.GPException("example", gp.GPErrorCode.LOGIN_BAD_PASSWORD)
        self.assertEqual(
            self.transmit(error), r"\error\\err\260\fatal\\errmsg\example\final" + "\\"
        )

    def test_check(self):
        self.assertEqual(
            self.transmit(gp.CheckException(), PSPHandler), "\\cur\\3584\\final\\"
        )

    def test_gp_types(self):
        for name, cls in gp.EXCEPTIONS.items():
            if issubclass(cls, gp.GPException):
                with self.subTest(name=name):
                    original = cls()
                    restored = frontend.EXCEPTIONS[name].from_dict(original.to_dict())
                    self.assertEqual(restored.to_dict(), original.to_dict())
                    assert isinstance(restored, ResponseBase)
                    restored.build()
                    self.assertTrue(restored.sending_buffer)

    def test_chat(self):
        raw = chat.IRCException("raw", chat.IRCErrorCode.NO_SUCH_NICK)
        self.assertEqual(self.transmit(raw, ChatHandler, irc.EXCEPTIONS), b"raw")
        nick = chat.NickNameInUseException("first", "second", "busy")
        self.assertIn("first second", self.transmit(nick, ChatHandler, irc.EXCEPTIONS))
        channel = chat.NoSuchChannelException("missing", "#test")
        self.assertIn(
            "player #test :missing", self.transmit(channel, ChatHandler, irc.EXCEPTIONS)
        )

    def test_web(self):
        error = auth.InvalidPasswordException("wrong", auth.CommandName.LOGIN_PROFILE)
        response = self.transmit(error, mapping=web.EXCEPTIONS)
        self.assertIn("LoginProfileResult", response.body)
        self.assertEqual(response.headers["Error"], "wrong")
        command = next(iter(sake.CommandName))
        response = self.transmit(
            sake.SakeException("unknown", command), mapping=records.EXCEPTIONS
        )
        self.assertIn(f"{command.value}Result", response.body)

    def test_unknown_and_invalid(self):
        handler = object.__new__(PCMHandler)
        handler._client = Mock()
        handler._exceptions_mapping = frontend.EXCEPTIONS
        for name in ("Unknown", "GPExceptionValidator", "GPException"):
            handler._http_result = {
                "exception_name": name,
                "exception_data": {"message": "bad", "error_code": -999},
            }
            with self.assertRaises(UniSpyException) as caught:
                handler._handle_unispy_error()
            self.assertIs(type(caught.exception), UniSpyException)
