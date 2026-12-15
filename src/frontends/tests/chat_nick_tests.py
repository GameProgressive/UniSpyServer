"""Replay chatConnectLogin without requiring SDK, Redis or PostgreSQL."""

from hashlib import md5
from unittest import TestCase
from unittest.mock import Mock, patch
from uuid import uuid4

from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backends.protocols.gamespy.chat import handlers, requests
from core.contracts.chat.exceptions import (
    LoginFailedException,
    NickNameInUseException,
    NoUniqueNickException,
)
from core.contracts.chat.results import NickResult
from frontends.gamespy.library.abstractions.contracts import ClientInfo
from frontends.gamespy.protocols.chat.aggregates.enums import CommandName
from frontends.gamespy.protocols.chat.applications.client import Client
from frontends.gamespy.protocols.chat.applications.client import ClientInfo as ChatInfo
from frontends.gamespy.protocols.chat.applications.handlers import (
    NickHandler,
    UserHandler,
)
from frontends.gamespy.protocols.chat.applications.switcher import Switcher
from frontends.gamespy.protocols.chat.contracts import requests as chat
from frontends.gamespy.protocols.chat.contracts import responses as irc

HASH = md5(b"test1234").hexdigest()


class ChatNickTests(TestCase):
    def setUp(self):
        engine = create_engine("sqlite://").execution_options(
            schema_translate_map={"gamespy": None}
        )
        self.addCleanup(engine.dispose)
        with engine.begin() as db:
            db.exec_driver_sql(
                "CREATE TABLE users(id, email, password, banned, deleted)"
            )
            db.exec_driver_sql("CREATE TABLE partner_accounts(user_id)")
            db.exec_driver_sql("CREATE TABLE profiles(id, user_id, nick)")
            db.exec_driver_sql(
                "CREATE TABLE subprofiles(profile_id, namespace_id, unique_nick)"
            )
            db.exec_driver_sql(
                "INSERT INTO users VALUES(6, 'probe@example.com', ?, 0, 0)", (HASH,)
            )
            db.exec_driver_sql("INSERT INTO profiles VALUES(3, 6, 'sdkuser')")
            db.exec_driver_sql(
                "INSERT INTO subprofiles VALUES(3, 7, 'UniqueSeven'), (3, 0, 'Different'), (3, 8, NULL)"
            )
        self.session = Session(engine)
        self.addCleanup(self.session.close)
        self.info = ClientInfo(
            server_id=uuid4(), client_ip="127.0.0.1", client_port=30123
        )
        self.client = Client.__new__(Client)
        self.client.info = ChatInfo()

    def login(self, line):
        request = requests.LoginRequest(
            info=self.info, data=chat.LoginRequest.gs_parse(line)
        )
        h = handlers.LoginHandler(request)
        h._session = self.session
        with patch.object(self.session, "add"), patch.object(self.session, "flush"):
            h._data_operate()
        return h

    def test_unique_login(self):
        self.replay(f"LOGIN 7 UniqueSeven {HASH}")

    def test_profile_login(self):
        self.replay(f"LOGIN 7 * {HASH} :sdkuser@probe@example.com")

    def test_namespace_zero(self):
        self.replay(
            f"LOGIN 0 * {HASH} :sdkuser@probe@example.com", "sdkuser", "sdkuser"
        )

    def replay(self, line, nick="*", expected="UniqueSeven"):
        login = self.login(line)
        response = irc.LoginResponse(login._result)
        response.build()
        self.assertEqual(response.sending_buffer, ":unispy.net 707 * 6 3\r\n")
        self.client.info.login_profile_id = login._result.profile_id
        switcher = Switcher(self.client, "")
        user = switcher._create_cmd_handlers(
            CommandName.USER, "USER  127.0.0.1 127.0.0.1 :Test"
        )
        assert isinstance(user, UserHandler)
        self.assertEqual(user._request.user_name, "profile3")
        request = requests.NickRequest(
            info=self.info, data=chat.NickRequest.gs_parse(f"NICK {nick}")
        )
        h = handlers.NickHandler(request)
        h._user, h._session = login._user, self.session
        h._data_operate()
        h._result_construct()
        assert isinstance(h._result, NickResult)
        response = irc.NickResponse(h._result)
        response.build()
        self.assertEqual(
            response.sending_buffer,
            f":unispy.net 001 {expected} :Welcome to UniSpy!\r\n",
        )
        frontend = switcher._create_cmd_handlers(CommandName.NICK, f"NICK {nick}")
        assert isinstance(frontend, NickHandler)
        frontend._result = h._result
        with patch(
            "frontends.gamespy.library.abstractions.handler.CmdHandlerBase._data_operate"
        ):
            frontend._data_operate()
        self.assertEqual(self.client.info.nick_name, expected)

    def test_wrong_password(self):
        with self.assertRaises(LoginFailedException):
            self.login("LOGIN 7 UniqueSeven bad")

    def test_missing_unique_nick(self):
        with self.assertRaises(NoUniqueNickException):
            self.login(f"LOGIN 8 * {HASH} :sdkuser@probe@example.com")

    def test_anonymous_wildcard(self):
        handler = Switcher(self.client, "")._create_cmd_handlers(
            CommandName.NICK, "NICK *"
        )
        with self.assertRaises(NoUniqueNickException):
            assert isinstance(handler, NickHandler)
            handler._request_check()

    def test_duplicate_login(self):
        session = Mock()
        session.flush.side_effect = IntegrityError(None, None, Mock(sqlstate="23505"))
        with self.assertRaises(NickNameInUseException):
            handlers.data.flush_nick(session, "*", "UniqueSeven")
