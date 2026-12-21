"""Cross-protocol SDK requests using the disposable PostgreSQL."""

import hashlib
import unittest
from functools import partial
from unittest.mock import Mock, patch
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backends.library.abstractions import handler_base
from backends.library.database.partner_auth import Partner, PartnerProfile, PartnerRule
from backends.library.database.pg_orm import SubProfiles, Users, get_engine
from backends.protocols.gamespy.chat import data as chat_data
from backends.protocols.gamespy.presence_connection_manager import tickets
from backends.protocols.gamespy.web_services.data import profile_for
from backends.routers.home import app
from backends.services.partner_auth import service
from backends.urls import (
    CHAT,
    PRESENCE_CONNECTION_MANAGER,
    PRESENCE_SEARCH_PLAYER,
    WEB_SERVICES,
)
from core.configs import CONFIG
from core.contracts.base import ClientInfo
from core.contracts.chat.exceptions import LoginFailedException
from core.log_manager import LogWriter
from core.settings import runtime_options
from frontends.gamespy.library.abstractions.connections import ServerParams
from frontends.gamespy.library.network.backend_client import backend
from frontends.gamespy.library.network.http_data import HttpData
from frontends.gamespy.library.network.tcp_handler import TcpConnection
from frontends.gamespy.protocols.chat.contracts.requests import LoginPreAuthRequest
from frontends.gamespy.protocols.presence_connection_manager.applications.client import (
    Client,
)
from frontends.gamespy.protocols.presence_connection_manager.contracts.requests import (
    LoginRequest,
)
from frontends.gamespy.protocols.presence_search_player.abstractions.contracts import (
    RequestBase as Search,
)
from frontends.gamespy.protocols.web_services.modules.auth.contracts.requests import (
    LoginRemoteAuthRequest,
)


@unittest.skipUnless(
    runtime_options.get("UNISPY_TEST_POSTGRES") == "1",
    "requires disposable PostgreSQL",
)
class PartnerLoginTests(unittest.TestCase):
    def setUp(self):
        self.db = self.enterContext(Session(get_engine()))
        self.issuer = "nas:" + uuid4().hex[:10]
        self.db.add(Partner(issuer=self.issuer))
        self.db.flush()
        self.db.add(
            PartnerRule(
                issuer=self.issuer,
                partner_id=11,
                namespace_id=16,
                game_names=["gmtest"],
            )
        )
        self.nick = uuid4().hex[:12]
        self.token, self.challenge = service.issue(
            self.db,
            binding="test-grant",
            issuer=self.issuer,
            partner_id=11,
            namespace_id=16,
            account_key=uuid4().hex,
            nick=self.nick,
            uniquenick=self.nick,
        )
        from frontends.verification.local import remember

        remember("partner", self.token, self.challenge)
        self.http = TestClient(app)
        self.addCleanup(self.http.close)
        self.enterContext(
            patch.object(handler_base, "get_engine", return_value=self.db.connection())
        )
        # Failed requests roll back only their own work on the shared test connection.
        self.enterContext(
            patch.object(
                handler_base,
                "Session",
                partial(Session, join_transaction_mode="create_savepoint"),
            )
        )
        self.info = ClientInfo(
            client_ip="127.0.0.1", client_port=25842, server_id=uuid4()
        )

    def call(self, path, packet, status=200):
        if isinstance(packet, LoginRequest):
            from frontends.verification.login import prepare_login

            prepare_login(packet)
        response = self.http.post(
            path,
            json={
                "info": self.info.model_dump(mode="json"),
                "data": packet.model_dump(mode="json"),
            },
        )
        self.assertEqual(status, response.status_code)
        self.assertNotIn(self.token, response.text)
        self.assertNotIn(self.challenge, response.text)
        return response.json().get("result", {})

    def proof(self, first, second):
        # Native GP SDK proof. The token is never prefixed by the partner ID.
        digest = hashlib.md5(self.challenge.encode()).hexdigest()
        return hashlib.md5(
            (digest + " " * 48 + self.token + first + second + digest).encode()
        ).hexdigest()

    def gp(self, server):
        response = self.proof("client", server)
        return (
            f"\\login\\\\challenge\\client\\authtoken\\{self.token}\\partnerid\\11"
            f"\\response\\{response}\\port\\0\\productid\\33\\gamename\\gmtest"
            "\\namespaceid\\16\\sdkrevision\\16\\id\\1\\final\\"
        )

    def chat(self, token, challenge, status=200, game="gmtest"):
        req = LoginPreAuthRequest.gs_parse(f"LOGINPREAUTH {token} {challenge}")
        req.game_name = game
        return self.call(CHAT + "/LoginPreAuthHandler", req, status)

    def web(self, challenge, status=200):
        raw = HttpData(
            headers={},
            path="/AuthService/AuthService.asmx",
            body=(
                "<Envelope><Body><LoginRemoteAuthWithGameId>"
                "<version>1</version><partnercode>11</partnercode><namespaceid>16</namespaceid><gameid>1</gameid>"
                f"<authtoken>{self.token}</authtoken><challenge>{challenge}</challenge>"
                "</LoginRemoteAuthWithGameId></Body></Envelope>"
            ),
        )
        return self.call(
            WEB_SERVICES + "/LoginRemoteAuthHandler",
            LoginRemoteAuthRequest.gs_parse(raw),
            status,
        )

    def test_sdk_login_and_handoffs(self):
        self.enterContext(patch.object(backend, "post", side_effect=self.http.post))
        params = ServerParams(
            CONFIG.servers["PresenceConnectionManager"], Client, LogWriter(Mock())
        )
        io = Mock(client_address=("127.0.0.1", 31003))
        conn = TcpConnection(io, params)
        conn.on_connected()
        self.addCleanup(conn.on_disconnected)
        server = io.request.sendall.call_args.args[0].decode().split("\\")[4]
        conn.on_received(self.gp(server).encode())
        response = io.request.sendall.call_args.args[0].decode()
        self.assertTrue(
            response.startswith(
                "\\rar\\namespaceid\\16\\partnerid\\11\\final\\\\lc\\2\\"
            )
        )
        self.assertIn("\\proof\\" + self.proof(server, "client"), response)
        ticket = response.split("\\lt\\")[1].split("\\")[0]
        pid = tickets.resolve(ticket, self.db)
        self.assertIsNotNone(pid)
        self.chat(ticket, "active", 450, "other")
        self.assertEqual(self.web(self.challenge)["profile_id"], pid)
        self.assertEqual(self.chat(self.token, self.challenge)["profile_id"], pid)
        self.assertEqual(
            self.db.query(SubProfiles).filter_by(profile_id=pid).one().product_id, 33
        )
        query = Search.gs_parse(
            f"\\profilelist\\\\searchprofileid\\{pid}\\namespaceid\\16\\lt\\{ticket}\\final\\"
        )
        self.assertFalse(
            self.call(PRESENCE_SEARCH_PLAYER + "/ProfileListHandler", query)["hidden"]
        )
        tickets.revoke(ticket, self.db)
        self.assertTrue(
            self.call(PRESENCE_SEARCH_PLAYER + "/ProfileListHandler", query)["hidden"]
        )

    def test_partner_context_replaces_sdk_defaults(self):
        packet = LoginRequest.gs_parse(self.gp("server"))
        packet.partner_id = 0
        packet.namespace_id = 0
        packet.server_challenge = "server"
        result = self.call(PRESENCE_CONNECTION_MANAGER + "/LoginHandler", packet)
        ticket = result["login_ticket"]
        self.assertEqual(result["partner_id"], 11)
        self.assertEqual(result["data"]["namespace_id"], 16)
        self.assertEqual(result["data"]["password_hash"], "")
        self.assertEqual(result["user_data"], "")
        self.assertEqual(
            self.chat(ticket, "active")["profile_id"], result["data"]["profile_id"]
        )

    def test_reject_pre_auth_before_creating_identity(self):
        packet = LoginRequest.gs_parse(self.gp("old"))
        packet.server_challenge = "new"
        self.call(PRESENCE_CONNECTION_MANAGER + "/LoginHandler", packet, 450)
        self.web("wrong", 450)
        self.chat(self.token, "wrong", 450)
        self.chat(self.token, self.challenge, 450, "other")
        service.revoke(self.db, self.token)
        self.db.flush()
        self.web(self.challenge, 450)
        self.assertEqual(
            self.db.query(PartnerProfile).filter_by(issuer=self.issuer).count(), 0
        )

    def test_game_bound_session_and_no_password_fallback(self):
        result = self.web(self.challenge)
        pid = result["profile_id"]
        session = result["session_token"]
        self.assertNotEqual(session, "example_token")
        self.assertEqual(profile_for(self.db, 1, session), pid)
        self.assertIsNone(profile_for(self.db, 2, session))
        rule = self.db.get(PartnerRule, (self.issuer, 11, 16))
        assert rule
        rule.enabled = False
        self.assertIsNone(profile_for(self.db, 1, session))
        rule.enabled = True
        user = self.db.get(Users, result["user_id"])
        assert user
        with self.assertRaises(LoginFailedException):
            chat_data.resolve_chat_login(
                namespace_id=16,
                password_hash=user.password,
                unique_nick=self.nick,
                nick=None,
                email=None,
                session=self.db,
            )
        user.banned = True
        self.db.flush()
        self.web(self.challenge, 450)
        self.assertIsNone(profile_for(self.db, 1, session))
