"""BFMC player rankings, GPCM authentication and atomic clan mutations."""

import secrets
import unittest
from unittest.mock import Mock, patch
from urllib.parse import urlencode
from uuid import uuid4

import sqlalchemy as sa
from fastapi import FastAPI, WebSocketDisconnect
from fastapi.testclient import TestClient
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

from backends.library.database.pg_orm import Profiles, SubProfiles, Users, get_engine
from backends.library.database.protocols.gamespy import (
    GamespyBfmcClans,
    GamespyBfmcPlayerStats,
)
from backends.protocols.gamespy.bfmc.handlers import BFMCHandler
from backends.protocols.gamespy.bfmc.notifications import listen
from backends.protocols.gamespy.bfmc.requests import BFMCRequest
from backends.protocols.gamespy.presence_connection_manager import tickets
from core.contracts.gateway import Request
from core.contracts.presence_connection_manager.enums import LoginStatus
from core.settings import runtime_options
from frontends.gamespy.protocols.presence_connection_manager.applications.clan_auth import (
    ClanNotice,
    authorization,
)
from frontends.gamespy.protocols.presence_connection_manager.applications.client import (
    Client,
)
from tests.integration.support.protocol_helpers import in_session

run_bfmc = in_session(BFMCHandler, BFMCRequest)


@unittest.skipUnless(
    runtime_options.get("UNISPY_TEST_POSTGRES") == "1",
    "disposable PostgreSQL only",
)
class BFMC(unittest.TestCase):
    def setUp(self):
        self.db = Session(get_engine())
        self.addCleanup(self.db.close)
        self.users = []
        self.ids = []
        self.tokens = []
        self.ns = secrets.randbelow(2**30) + 1
        env = patch.dict(
            runtime_options,
            UNISPY_BFMC_NAMESPACE_ID=str(self.ns),
            UNISPY_BFMC_NOTIFICATIONS="false",
        )
        env.start()
        self.addCleanup(env.stop)
        for i in range(3):
            name = uuid4().hex[:15]
            user = Users(email=name + "@example.test", password="example")
            self.db.add(user)
            self.db.flush()
            self.users.append(user)
            profile = Profiles(user_id=user.id, nick=name)
            self.db.add(profile)
            self.db.flush()
            self.db.add(
                SubProfiles(
                    profile_id=profile.id,
                    namespace_id=self.ns,
                    unique_nick=f"player{i}",
                )
            )
            self.db.flush()
            self.ids.append(profile.id)
            token = secrets.token_urlsafe(16) + "__"
            tickets.save(token, profile.id, self.db, ttl=60)
            self.tokens.append(token)
        self.a, self.b, self.c = self.ids

    def call(self, action: str, actor: int | None = None, **params):
        section = "Stats" if action in ("getplayerinfo", "stats") else "Clans"
        if actor is not None:
            params["authtoken"] = self.tokens[actor]
        result = run_bfmc(
            self.db,
            Request(
                method="POST",
                path=f"/BFMC/{section}/{action}.aspx",
                query=urlencode(params),
            ),
        )
        self.assertEqual(result.status, 200)
        return result.body.decode()

    def test_stats(self):
        self.assertEqual(self.call("getplayerinfo"), ",".join(["0", "1"] + ["0"] * 25))
        for i, pid in enumerate(self.ids):
            self.db.execute(
                pg.insert(GamespyBfmcPlayerStats)
                .values(
                    {
                        "profileid": sa.bindparam("p_pid"),
                        "score": sa.bindparam("p_score"),
                        "pph": 31,
                        "kills": 9,
                        "deaths": 4,
                        "k2": sa.bindparam("p_kills"),
                        "s2": 10,
                        "bod": 7,
                        "pld": 8,
                    }
                )
                .execution_options(dml_strategy="orm"),
                {"p_pid": pid, "p_score": 10 * i, "p_kills": i},
            )
        self.assertEqual(
            self.call("getplayerinfo", pid=self.c).split(",")[:4],
            ["20", "1", "31", "9"],
        )
        self.assertEqual(
            self.call("stats", sort="score", pid=self.b),
            "1,player2,20\r\n-2,player1,10\r\n3,player0,0",
        )
        self.assertEqual(
            self.call("stats", sort="rank", pid=f"{self.a},{self.c}"),
            "1,player2,1,31,20\r\n-2,player0,1,31,0",
        )
        self.assertTrue(
            self.call("stats", sort="ratio").startswith("1,player0,225.000000")
        )
        self.assertTrue(
            self.call("stats", sort="ratio", k_filter="sniper").startswith(
                "1,player2,20.000000"
            )
        )
        self.assertTrue(self.call("stats", sort="vehicles").startswith("1,player0,7"))
        self.assertEqual(self.call("stats", sort="kills", k_filter="unknown"), "")

    def test_membership_and_permissions(self):
        self.assertEqual(
            self.call("createclan", authtoken="invalid", name="Alpha", tag="AL"),
            "CANTJOIN",
        )
        self.assertEqual(self.call("createclan", 0, name="Alpha", tag="AL"), "OK")
        self.assertEqual(
            self.call("createclan", 2, name="Other", tag="AL"), "NAMEINUSE"
        )
        self.assertEqual(
            self.call("createclan", 2, name="Other,Injected", tag="AB"), "ERROR"
        )
        info = self.call("claninfo", profileid=self.a)
        self.assertEqual(info, self.call("claninfo", name="AL"))
        self.assertIn("lastreportdate,69_1337_69", info)
        cid = info.split("\r\n")[1].split(",")[1]
        self.assertTrue(
            self.call("leaderboard", clanid=cid).startswith(f"OK\r\n{cid},")
        )
        self.assertEqual(self.call("updateclan", 0, region=2, info="sample"), "OK")
        self.assertEqual(self.call("addmember", 0, profileid=self.b), "OK")
        self.assertEqual(
            self.call("clanmembers", clanid=cid), f"OK\r\n{self.a},0\r\n{self.b},2"
        )
        self.assertEqual(self.call("addmember", 1, profileid=self.c), "NOTLEADER")
        self.assertEqual(self.call("deletemember", 0, profileid=self.a), "NOTLEADER")
        self.assertEqual(self.call("changerank", 0, profileid=self.b, rank=0), "OK")
        self.assertEqual(self.call("disband", 0), "NOTLEADER")
        self.assertEqual(self.call("addmember", 0, profileid=self.c), "OK")
        self.assertEqual(self.call("deletemember", 2, profileid=self.c), "OK")
        self.assertEqual(self.call("clanmessage", 1, message=r"hello\final"), "ERROR")
        self.assertEqual(self.call("disband", 1), "OK")
        self.assertEqual(self.call("clanmembers", clanid=cid), "\r\n")

    def test_banned_and_revoked(self):
        self.users[0].banned = True
        self.db.flush()
        self.assertEqual(self.call("createclan", 0, name="Alpha", tag="AA"), "CANTJOIN")
        tickets.revoke(self.tokens[1], self.db)
        self.assertEqual(self.call("createclan", 1, name="Beta", tag="BB"), "CANTJOIN")

    def test_committed_websocket_notifications(self):
        env = patch.dict(
            runtime_options,
            UNISPY_BFMC_NOTIFICATIONS="1",
            UNISPY_BFMC_SIGNING_KEY=uuid4().hex,
        )
        env.start()
        self.addCleanup(env.stop)
        app = FastAPI()
        app.websocket("/clans")(listen)
        with TestClient(app) as api:
            with (
                self.assertRaises(WebSocketDisconnect),
                api.websocket_connect("/clans"),
            ):
                self.fail("Unauthenticated websocket accepted")
            with api.websocket_connect(
                "/clans", headers={"authorization": authorization()}
            ) as ws:
                self.assertEqual(
                    self.call("createclan", 0, name="Example", tag="EG"), "OK"
                )
                self.assertEqual(self.call("addmember", 0, profileid=self.b), "OK")
                users = [user.id for user in self.users]
                self.db.commit()
                try:
                    envelope = ws.receive_text()
                    msg = ClanNotice.verified(envelope)
                    self.assertEqual(
                        (msg.sender, msg.recipients, msg.message),
                        (self.a, [self.b], "BFMCC-UPDATE\t"),
                    )
                    peer = Mock()
                    peer.info.login_status = LoginStatus.COMPLETED
                    peer.info.proof_verified = True
                    peer.info.namespace_id = self.ns
                    peer.info.profile_id = self.b
                    with patch.object(Client, "client_pool", {"test": peer}):
                        Client.websocket_message_callback(envelope)
                        self.assertTrue(
                            peer.connection.send.call_args.args[0].endswith(
                                b"BFMCC-UPDATE\t\\final\\"
                            )
                        )
                        peer.info.proof_verified = False
                        Client.websocket_message_callback(envelope)
                        peer.connection.send.assert_called_once()
                        with self.assertRaises(ValueError):
                            Client.websocket_message_callback(envelope + " ")
                finally:
                    self.db.execute(
                        sa.delete(GamespyBfmcClans)
                        .where(
                            sa.and_(
                                (GamespyBfmcClans.name == sa.literal("Example")),
                                (GamespyBfmcClans.tag == sa.literal("EG")),
                            )
                        )
                        .execution_options(synchronize_session=False)
                    )
                    self.db.execute(
                        sa.delete(SubProfiles)
                        .where(SubProfiles.profile_id == sa.any_(sa.bindparam("ids")))
                        .execution_options(synchronize_session=False),
                        {"ids": self.ids},
                    )
                    self.db.execute(
                        sa.delete(Profiles)
                        .where(Profiles.id == sa.any_(sa.bindparam("ids")))
                        .execution_options(synchronize_session=False),
                        {"ids": self.ids},
                    )
                    self.db.execute(
                        sa.delete(Users)
                        .where(Users.id == sa.any_(sa.bindparam("ids")))
                        .execution_options(synchronize_session=False),
                        {"ids": users},
                    )
                    for token in self.tokens:
                        tickets.revoke(token, self.db)
                    self.db.commit()
