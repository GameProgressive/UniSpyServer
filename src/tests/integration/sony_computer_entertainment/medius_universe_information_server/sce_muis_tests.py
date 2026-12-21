"""MUIS catalog masks, authenticated account lookups and leaderboard windows."""

import json
import unittest
from struct import pack
from unittest.mock import patch
from uuid import uuid4

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

from backends.library.database.engine import get_engine
from backends.library.database.protocols.sony_computer_entertainment import (
    SceMasAccounts,
    SceMuisAnnouncements,
    SceMuisClanMembers,
    SceMuisClans,
    SceMuisUniverses,
)
from backends.protocols.sony_computer_entertainment import (
    medius_universe_information_server as muis,
)
from backends.protocols.sony_computer_entertainment.medius import Channel
from backends.routers.sony_computer_entertainment.medius_universe_information_server import (
    COMMANDS as MUIS_COMMANDS,
)
from core.contracts.gateway import Request
from frontends.sony_computer_entertainment.library.medius.text import fixed
from core.settings import runtime_options
from tests.integration.support.protocol_helpers import commands_in_session

run_muis = commands_in_session("MUIS", MUIS_COMMANDS)


@unittest.skipUnless(
    runtime_options.get("UNISPY_TEST_POSTGRES") == "1", "disposable PostgreSQL only"
)
class UniverseTests(unittest.TestCase):
    def setUp(self):
        self.db = Session(get_engine())
        self.addCleanup(self.db.close)
        self.token = uuid4().hex
        env = patch.dict(
            runtime_options,
            UNISPY_MUIS_HTTP_TOKEN=self.token,
            UNISPY_MUIS_SVO_URL="http://example.test/",
        )
        env.start()
        self.addCleanup(env.stop)

    def api(self, path: str, body: dict | None = None, expected: int = 200):
        path, _, query = path.partition("?")
        req = Request(
            method="POST" if body else "GET",
            path=path,
            query=query,
            headers={"authorization": "Bearer " + self.token},
            body=json.dumps(body).encode() if body else b"",
        )
        result = run_muis(self.db, req)
        self.assertEqual(result.status, expected)
        return json.loads(result.body) if result.body else {}

    def test_api_requires_token(self):
        req = Request(method="GET", path="/accounts/1")
        self.assertEqual(run_muis(self.db, req).status, 401)
        with patch.dict(runtime_options, UNISPY_MUIS_HTTP_TOKEN=""):
            self.assertEqual(run_muis(self.db, req).status, 503)

    def test_stats_and_leaderboard(self):
        ids = []
        for score in (5, 11, 5):
            name = uuid4().hex
            aid = self.db.scalar(
                pg.insert(SceMasAccounts)
                .values({"username": sa.bindparam("p_name"), "password": ""})
                .returning(SceMasAccounts.accountid)
                .execution_options(dml_strategy="orm"),
                {"p_name": name},
            )
            ids.append(aid)
            self.assertEqual(
                self.api("/accounts/by-name/" + name),
                {"accountid": aid, "username": name},
            )
            self.api(
                f"/accounts/{aid}/stats",
                {"app_id": 10724, "wide_stats": [1, score]},
                204,
            )
            self.assertEqual(
                self.api(f"/accounts/{aid}/stats?app_id=10444")["wide_stats"],
                [1, score],
            )
        query = "?app_id=10724&stat_index=1"
        page = self.api("/leaderboards/players" + query + "&size=2")
        self.assertEqual(page["total"], 3)
        self.assertEqual([e["accountid"] for e in page["entries"]], [ids[1], ids[0]])
        around = self.api(f"/leaderboards/players/around/{ids[0]}" + query)
        self.assertEqual([e["rank"] for e in around["entries"]], [1, 2, 3])
        self.api("/leaderboards/players" + query + "&size=1001", expected=400)
        self.api("/leaderboards/players/around/0" + query, expected=404)
        self.api(
            f"/accounts/{ids[0]}/stats", {"app_id": 10724, "wide_stats": [2**32]}, 400
        )
        clan = self.db.scalar(
            pg.insert(SceMuisClans)
            .values({"app_id": 10724, "name": "friends"})
            .returning(SceMuisClans.clanid)
            .execution_options(dml_strategy="orm")
        )
        self.db.execute(
            pg.insert(SceMuisClanMembers)
            .values(
                {"clan_id": sa.bindparam("p_cid"), "accountid": sa.bindparam("p_aid")}
            )
            .execution_options(dml_strategy="orm"),
            {"p_cid": clan, "p_aid": ids[0]},
        )
        self.assertEqual(self.api(f"/clans/{clan}")["member_count"], 1)
        self.assertEqual(self.api(f"/clans/{clan}/members")[0]["accountid"], ids[0])
        self.assertEqual(self.api("/universe/status?app_id=10724")["players_online"], 0)

    def test_variable_information_and_news(self):
        channel = Channel(service="muis", connection_id="demo", app_id=999)
        self.db.execute(
            pg.insert(SceMuisAnnouncements)
            .values({"app_id": 0, "body": "hello"})
            .execution_options(dml_strategy="orm")
        )
        req = Request(method="TCP")
        mid = bytes(range(21))
        data = pack("<H21s3xI8x", 0xC801, mid, 512 + 8 + 4 + 2)
        from core.contracts.sony_computer_entertainment.commands import Command
        from frontends.sony_computer_entertainment.library.medius.application import (
            decode,
        )

        data = decode(
            Command(operation="", tag=11, payload=data), "GetUniverseInformation"
        ).application
        url, info, news = muis.handle_app(self.db, channel, req, data)
        self.assertEqual(
            url, pack("<H21x", 0x1E04) + fixed("http://example.test/", 128)
        )
        self.assertEqual(
            info,
            pack("<H21siIi", 0x1104, mid, 0, 526, 1)
            + fixed("UniSpy Default Universe", 128)
            + pack("<B3x", 1),
        )
        self.assertEqual(
            news,
            pack("<H21s3xi", 0xC901, mid, 0) + fixed("hello", 256) + pack("<B3x", 1),
        )
        self.assertEqual(self.api("/announcements?app_id=0")[0]["body"], "hello")
        channel.version = 109
        self.assertEqual(
            muis.handle_app(self.db, channel, req, data)[0][23:],
            b"\x15http://example.test/",
        )
        self.db.execute(
            sa.update(SceMuisUniverses)
            .values({"enabled": sa.false()})
            .where(SceMuisUniverses.app_id == sa.literal(0))
            .execution_options(synchronize_session=False)
        )
        self.assertEqual(
            muis.handle_app(self.db, channel, req, data),
            [pack("<H21siIi128xB3x", 0x1104, mid, 1, 526, 0, 1)],
        )
