"""Replay gpFindPlayers through the GPSP frontend, FastAPI and PostgreSQL."""

from core.settings import runtime_options
from unittest import TestCase, skipUnless
from unittest.mock import Mock, patch
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backends.library.abstractions import handler_base
from backends.library.database.pg_orm import Profiles, SubProfiles, Users, get_engine
from backends.routers.gamespy.presence_search_player import router
from backends.routers.home import app
from backends.urls import PRESENCE_SEARCH_PLAYER
from core.configs import CONFIG
from core.contracts.presence_connection_manager.enums import GPStatusCode
from core.log_manager import LogWriter
from frontends.gamespy.library.abstractions.connections import ServerParams
from frontends.gamespy.library.network.backend_client import backend
from frontends.gamespy.library.network.tcp_handler import TcpConnection
from frontends.gamespy.protocols.presence_search_player.applications.client import (
    Client,
)


class PMatchTests(TestCase):
    def setUp(self):
        self.enterContext(patch.object(CONFIG.unittest, "is_raise_except", False))
        http = TestClient(app)
        self.addCleanup(http.close)
        self.enterContext(patch.object(backend, "post", side_effect=http.post))
        params = ServerParams(
            CONFIG.servers["PresenceSearchPlayer"], Client, LogWriter(Mock())
        )
        handler = Mock(client_address=("127.0.0.1", 39001))
        self.send = handler.request.sendall
        self.conn = TcpConnection(handler, params)
        self.conn.on_connected()
        self.addCleanup(self.conn.on_disconnected)

    def replay(self, wire):
        self.send.reset_mock()
        self.conn.on_received(wire.encode() + b"\\final\\")
        self.send.assert_called_once()
        return self.send.call_args.args[0].decode()

    def test_single_route_and_parse_error(self):
        path = f"{PRESENCE_SEARCH_PLAYER}/PMatchHandler"
        self.assertEqual(
            sum(getattr(r, "path", None) == path for r in router.routes), 1
        )
        # Invalid IDs must fail before any database query.
        with patch.object(handler_base, "get_engine", return_value=None):
            for fields in (
                "productid\\42",
                "profileid\\abc",
                "profileid\\-1",
                "profileid\\4294967296",
                "profileid\\123\\productid\\invalid",
                "profileid\\123\\productid\\",
            ):
                with self.subTest(fields=fields):
                    reply = self.replay(f"\\pmatch\\\\{fields}")
                    self.assertTrue(reply.startswith("\\error\\\\err\\1\\"))

    @skipUnless(
        runtime_options.get("UNISPY_TEST_POSTGRES") == "1",
        "requires disposable PostgreSQL",
    )
    def test_match_filters_and_invitation_preferences(self):
        # Keep fixtures and the HTTP handler on one uncommitted connection.
        db = self.enterContext(Session(get_engine()))
        self.enterContext(
            patch.object(handler_base, "get_engine", return_value=db.connection())
        )
        name = uuid4().hex[:10]
        user = Users(email=f"{name}@example.test", password="fixture")
        db.add(user)
        db.flush()

        def player(label, product, status=GPStatusCode.PLAYING, namespace=0):
            profile = Profiles(
                user_id=user.id, nick=name + label, status=status, status_string="ready"
            )
            db.add(profile)
            db.flush()
            db.add(
                SubProfiles(
                    profile_id=profile.id,
                    namespace_id=namespace,
                    product_id=product,
                    game_name=name + str(product),
                )
            )
            db.flush()
            return profile

        owner = player("owner", 42)
        target = player("target", 42)
        other = player("other", 7)
        player("offline", 42, GPStatusCode.OFFLINE)
        player("elsewhere", 42, namespace=17)

        def result(profile):
            return f"\\psr\\{profile.id}\\nick\\{profile.nick}\\status\\ready\\statuscode\\2\\psrdone\\final\\"

        sdk = f"\\pmatch\\\\sesskey\\123\\profileid\\{owner.id}\\productid\\42\\gamename\\{name}7"
        self.assertEqual(self.replay(sdk), result(target))
        compact = f"\\pmatch\\profileid\\{owner.id}\\gamename\\{name.upper()}7"
        self.assertEqual(self.replay(compact), result(other))
        target.extra_info = {"invitable_products": []}
        db.flush()
        self.assertEqual(self.replay(sdk), "\\psrdone\\final\\")
        other.extra_info = {"invitable_products": [42, 43]}
        db.flush()
        self.assertEqual(self.replay(sdk), result(other))
