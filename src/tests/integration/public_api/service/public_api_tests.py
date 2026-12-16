from core.settings import runtime_options
import hashlib
import json
import unittest
from unittest.mock import patch

from sqlalchemy import text
from sqlalchemy.orm import Session

from backends.library.database.engine import get_engine
from backends.protocols.public_api.service.handlers import CatalogHandler
from backends.protocols.public_api.service.requests import CatalogRequest
from core.contracts.gateway import Request
from tests.integration.support.protocol_helpers import in_session

handle = in_session(CatalogHandler, CatalogRequest)


@unittest.skipUnless(
    runtime_options.get("UNISPY_TEST_POSTGRES") == "1", "disposable PostgreSQL"
)
class PublicTests(unittest.TestCase):
    def setUp(self):
        self.db = self.enterContext(Session(get_engine()))
        self.db.execute(
            text(
                """INSERT INTO gamespy.games(game_id,game_name,secret_key,description) VALUES (999976,'testpublic','private-title-key','Sample')"""
            )
        )
        self.pid = self.db.scalar(
            text("""
            WITH u AS (INSERT INTO gamespy.users(email,password) VALUES ('testpublic@example.test',md5('valid')) RETURNING id)
            INSERT INTO gamespy.profiles(user_id,nick,status,extra_info) SELECT id,'TestPublic',1,'{"country":"cn"}' FROM u RETURNING id
            """)
        )
        self.db.execute(
            text(
                "INSERT INTO gamespy.subprofiles(profile_id,unique_nick,game_name) VALUES (:id,'TestUnique','testpublic')"
            ),
            {"id": self.pid},
        )

    def call(self, url, method="GET", data=None, headers=None, status=200):
        path, _, query = url.partition("?")
        reply = handle(
            self.db,
            Request(
                method=method,
                path=path,
                query=query,
                headers=headers or {},
                body=json.dumps(data).encode(),
            ),
        )
        self.assertEqual(reply.status, status, reply.body[:300])
        for value in (
            b"private-title-key",
            b"testpublic@example",
            b"192.0.2.234",
            b"private-host",
            hashlib.md5(b"valid").hexdigest().encode(),
        ):
            self.assertNotIn(value, reply.body)
        return json.loads(reply.body) if reply.body else {}

    def test_browser(self):
        server = self.db.scalar(
            text("""INSERT INTO gamespy.game_server_caches
            (server_id,host_ip_address,game_name,query_report_port,status,data,available)
            VALUES (gen_random_uuid(),'192.0.2.234','testpublic',5000,0,
            '{"password":"private-host","player_0":"Joe","score_0":"5","hostip":"192.0.2.234","admin":"private-host"}',true)
            RETURNING id""")
        )
        self.assertTrue(self.call("/v1/games")["games"])
        self.assertEqual(self.call("/v1/games/testpublic")["liveServerCount"], 1)
        self.assertTrue(self.call("/v1/servers")["servers"])
        detail = self.call(f"/v1/servers/{server}")
        self.assertTrue(detail["locked"])
        self.assertEqual(detail["playerList"]["rows"][0]["name"], "Joe")
        self.call("/v1/servers/unknown", status=404)
        self.assertGreater(self.call("/v1/stats/overview")["supportedGames"], 0)
        self.assertGreater(self.call("/v1/stats/regions")["totalRegistered"], 0)
        self.assertGreater(self.call("/v1/players/countries")["countries"]["CN"], 0)
        self.assertIn("competitions", self.call("/v1/competitions"))

    def test_board(self):
        self.db.execute(
            text("""INSERT INTO gamespy.atlas_statistics(game_id,version,category,scope,owner_id,rating,wins)
            VALUES (999976,1,'Overall','Player',:id,1100,3),(999976,2,'Overall','Player',:id,1200,6)"""),
            {"id": self.pid},
        )
        base = "/v1/leaderboards/testpublic"
        board = self.call(base + "?search=public&page_size=101")
        self.assertEqual(board["total"], 1)
        self.assertEqual(board["pageSize"], 100)
        self.assertEqual(board["entries"][0]["metric"], 1200)
        self.assertEqual(self.call(base + f"/players/{self.pid}")["secondary"], 6)
        self.assertEqual(self.call(base + "?page=1")["entries"], [])
        self.call(base + "?page=X", status=400)
        self.call(base + "/players/none", status=404)

    def test_claims(self):
        base = "/v1/claims"
        self.enterContext(
            patch.dict(runtime_options, UNISPY_PUBLIC_API_SERVICE_TOKEN="x" * 32)
        )
        auth = {"authorization": "Bearer " + "x" * 32}
        claim = {"sub": "A", "uniquenick": "testunique", "password": "valid"}
        self.call(base, "POST", claim, status=401)
        self.call(base, "POST", {**claim, "password": "wrong"}, auth, 401)
        key = self.call(base, "POST", claim, auth, 201)["claim"]["id"]
        self.assertEqual(self.call(base, "POST", claim, auth)["claim"]["id"], key)
        self.call(base, "POST", {**claim, "sub": "B"}, auth, 409)
        self.assertEqual(
            self.call(base + "?sub=A", headers=auth)["claims"][0]["gameId"], 999976
        )
        self.call(f"{base}/{key}?sub=B", "DELETE", headers=auth, status=404)
        self.call(f"{base}/{key}?sub=A", "DELETE", headers=auth, status=204)

    def test_events(self):
        request = Request(method="GET", path="/v1/events")
        first = handle(self.db, request)
        self.assertIn(b"event: ready", first.body)
        request.headers["last-event-id"] = first.headers["ETag"].strip('"')
        self.assertIn(b"heartbeat", handle(self.db, request).body)
        self.db.execute(
            text("UPDATE gamespy.profiles SET status=0 WHERE id=:id"), {"id": self.pid}
        )
        self.assertIn(b"event: change", handle(self.db, request).body)
