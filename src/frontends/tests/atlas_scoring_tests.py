"""SC v2 codec, HTTP dispatch, persistence, and replay tests."""

import hashlib
import os
import struct
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from unittest.mock import Mock, patch
from uuid import UUID, uuid4
from xml.etree import ElementTree as ET

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from backends.library.database.atlas import AtlasStatistic, AtlasStatQuery
from backends.library.database.engine import get_engine
from backends.library.database.gamespy import (
    AtlasConnection,
    AtlasSession,
    Games,
    Profiles,
    Users,
    WebSession,
)
from backends.protocols.gamespy.web_services.atlas_report import validate_snapshot
from backends.protocols.gamespy.web_services.data import issue_session, token_digest
from backends.routers.gamespy import atlas, web_services
from core.configs import CONFIG
from frontends.gamespy.library.network.backend_client import backend
from frontends.gamespy.library.network.http_data import HttpData
from frontends.gamespy.protocols.web_services.applications.client import Client
from frontends.gamespy.protocols.web_services.modules.altas.applications.statistics import (
    NAMESPACE,
)

SUBMIT = "/ATLAS/SubmissionService/2.0/SubmissionService.asmx"
STATS = "/ATLAS/DataService/2.0/StatisticsService.svc"


def sign(data: bytes):
    blank = data[:8] + bytes(16) + data[24:]
    return blank[:8] + hashlib.md5(blank).digest() + blank[24:]


def snapshot(
    a: UUID, b: UUID, *, flags=1, status=0, version=7, results=(0, 1), ranked=False
):
    # Equivalent to the SDK ReportStats two-player report. Integer keys are
    # big endian, floats little endian and strings have a 7-bit byte length.
    roster = struct.pack(">16sI16sI", a.bytes, 12, b.bytes, 8)
    outcomes = struct.pack(">4I", *results, *results)
    keys = (
        struct.pack(">HHiHHhHHbHH", 1, 0, -123456, 2, 1, -1234, 3, 2, -12, 4, 3)
        + b"\x82\x01"
        + b"x" * 130
        + struct.pack(">HH", 5, 4)
        + struct.pack("<f", 1.5)
        + struct.pack(">HHq", 6, 5, -1234567890123)
    )
    if ranked:
        keys += struct.pack(">HHb", 74, 2, 1)
    player = struct.pack(">HHHiH", 1, 9, 0, 42, 0)
    team = struct.pack(">HHHbH", 1, 11, 2, 1, 0)
    sections = (roster, bytes(32), outcomes, keys, player, team)
    header = struct.pack(
        ">II16sII6H6I",
        2,
        version,
        bytes(16),
        status,
        flags,
        2,
        2,
        6 + int(ranked),
        1,
        1,
        0,
        *map(len, sections),
    )
    return sign(header + b"".join(sections))


class ReportTests(unittest.TestCase):
    def test_sdk_types_and_roster_order(self):
        a, b = uuid4(), uuid4()
        report = validate_snapshot(snapshot(a, b), a)
        self.assertEqual(
            report.values,
            {1: -123456, 2: -1234, 3: -12, 4: b"x" * 130, 5: 1.5, 6: -1234567890123},
        )
        self.assertEqual(report.players[a].values, {9: 42})
        self.assertEqual(report.players[b].result, 1)
        self.assertEqual(report.teams, {12: (0, {11: 1}), 8: (1, {})})

    def test_bad_sections_outcomes_and_checksums(self):
        a, b = uuid4(), uuid4()
        valid = snapshot(a, b)
        for data in (
            valid[:48],
            sign(valid[:-1]),
            valid[:-1] + b"Z",
            snapshot(a, a),
            snapshot(a, b, flags=4),
            snapshot(a, b, status=3),
            snapshot(a, b, results=(0, 6)),
            sign(valid[:36] + b"\x00\x01" + valid[38:]),
            sign(
                valid.replace(struct.pack("<f", 1.5), struct.pack("<f", float("nan")))
            ),
        ):
            with self.assertRaises(ValueError):
                validate_snapshot(data, a)
        with self.assertRaises(ValueError):
            validate_snapshot(valid, uuid4())


@unittest.skipUnless(
    os.getenv("UNISPY_TEST_POSTGRES") == "1", "requires disposable PostgreSQL"
)
class CompetitionTests(unittest.TestCase):
    def setUp(self):
        self.game = 10_000_000 + uuid4().int % 100_000_000
        self.accounts: list[int] = []
        with Session(get_engine()) as db, db.begin():
            db.add(
                Games(game_id=self.game, game_name="redalert3pc", description="test")
            )
            self.host, self.host_id = self.account(db)
            self.peer, self.peer_id = self.account(db)
        self.addCleanup(self.clean_game)
        app = FastAPI()
        app.include_router(atlas.router)
        app.include_router(web_services.router)
        self.http = self.enterContext(TestClient(app))
        self.enterContext(patch.object(backend, "post_json", side_effect=self.forward))
        self.enterContext(patch.object(CONFIG.unittest, "is_raise_except", True))
        self.enterContext(patch.object(CONFIG.unittest, "is_collect_request", False))
        start = self.submit(self.host, "CreateSession")
        self.sid = start["csid"]
        self.a = UUID(self.submit(self.host, "SetReportIntention")["ccid"])
        self.assertEqual(str(self.a), start["ccid"])
        self.b = UUID(self.submit(self.peer, "SetReportIntention")["ccid"])

    def account(self, db: Session):
        user = Users(email=f"{uuid4().hex}@test.invalid", password=uuid4().hex)
        db.add(user)
        db.flush()
        self.accounts.append(user.id)
        profile = Profiles(user_id=user.id, nick=uuid4().hex)
        db.add(profile)
        db.flush()
        return issue_session(db, self.game, profile.id), profile.id

    def clean_game(self):
        with Session(get_engine()) as db, db.begin():
            sessions = select(AtlasSession.id).where(AtlasSession.game_id == self.game)
            db.execute(
                delete(AtlasConnection).where(AtlasConnection.session_id.in_(sessions))
            )
            for table in (
                AtlasStatistic,
                AtlasStatQuery,
                AtlasSession,
                WebSession,
                Games,
            ):
                db.execute(delete(table).where(table.game_id == self.game))

            db.execute(delete(Profiles).where(Profiles.user_id.in_(self.accounts)))
            db.execute(delete(Users).where(Users.id.in_(self.accounts)))

    def forward(self, url, **kwargs):
        response = self.http.post(url, **kwargs)
        self.assertEqual(response.status_code, 200, response.text[:300])
        return response.status_code, response.json()

    def exchange(self, path, token, action, body):
        namespace = (
            NAMESPACE
            if path == STATS
            else "http://gamespy.net/atlas/services/submissionservice/"
        )
        request = HttpData(
            path=path,
            headers={"sessiontoken": token},
            body=(
                '<soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"><soap:Body>'
                f'<{action} xmlns="{namespace}">{body}</{action}></soap:Body></soap:Envelope>'
            ),
        )
        client = Client.__new__(Client)
        client.server_config = CONFIG.servers["WebServices"]
        client.connection = Mock(remote_ip="127.0.0.1", remote_port=1024)
        client.logger = Mock()
        client.crypto = None
        client._log_prefix = ""
        switch = client._create_switcher(request)
        assert switch is not None
        switch.handle()
        client.connection.send.assert_called_once()
        reply = client.connection.send.call_args.args[0]
        self.assertEqual(reply.headers["Content-Length"], len(reply.body.encode()))
        return ET.fromstring(reply.body)

    def submit(self, token, action, **fields):
        if action != "CreateSession":
            fields["csid"] = self.sid
        fields["gameid"] = self.game
        body = "".join(f"<{k}>{v}</{k}>" for k, v in fields.items())
        reply = self.exchange(SUBMIT, token, action, body)
        return {item.tag: str(item.text) for item in reply}

    def send(self, token, cid, report):
        return self.submit(
            token, "SubmitReportData", ccid=cid, snapshotData=report.hex()
        )["result"]

    def query(self, token, action="GetPlayerStats", version=7, queryid=None, **params):
        body = f"<gameid>{self.game}</gameid><version>{version}</version>"
        if queryid:
            body += f"<queryid>{queryid}</queryid>"
        if params:
            body += (
                "<parameters>"
                + "".join(
                    f"<parameter><name>{k}</name><value>{v}</value></parameter>"
                    for k, v in params.items()
                )
                + "</parameters>"
            )
        reply = self.exchange(STATS, token, action, f"<request>{body}</request>")
        return reply.findtext(".//{*}number"), {
            s.get("n"): s.get("v") for s in reply.findall(".//{*}s")
        }

    def test_full_flow_concurrent_replay_and_rank(self):
        report = snapshot(self.a, self.b)

        def send(_):
            return self.send(self.host, self.a, report)

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(list(pool.map(send, range(2))), ["0", "0"])
        self.assertEqual(self.send(self.peer, self.b, report), "0")
        self.assertEqual(
            self.send(self.host, self.a, snapshot(self.a, self.b, results=(1, 0))), "1"
        )
        code, player = self.query(self.host, pageindex=1, pagesize=1)
        self.assertEqual(code, "0")
        self.assertEqual(
            (player["ELO"], player["GAMES"], player["WINS"]), ("1016", "1", "1")
        )
        _, other = self.query(self.peer, profileid=self.peer_id)
        self.assertEqual(
            (other["ELO"], other["GS_RANK"], other["LOSSES"]), ("984", "2", "1")
        )
        self.assertEqual(
            self.query(self.host, "GetTeamStats", teamid=12)[1]["WINS"], "1"
        )
        self.assertEqual(self.query(self.host, "GetGameStats"), ("0", {"GAMES": "1"}))
        self.assertEqual(self.query(self.host, version=8), ("0", {}))
        self.assertEqual(self.query(self.host, pageindex=1, pagesize=1001), ("2", {}))

    def test_rejects_wrong_owners_and_broken_games_do_not_score(self):
        report = snapshot(self.a, self.b)
        self.assertEqual(self.send(self.peer, self.a, report), "1")
        self.assertEqual(self.send(self.host, self.a, snapshot(self.a, uuid4())), "1")
        self.assertEqual(self.send("invalid", self.a, report), "1")
        self.assertEqual(self.query("invalid"), ("90", {}))
        self.assertEqual(self.send(self.peer, self.b, report), "0")
        self.assertEqual(
            self.send(self.host, self.a, snapshot(self.a, self.b, status=2)), "0"
        )
        self.assertEqual(self.query(self.peer), ("0", {}))

    def test_ranked_query_bindings(self):
        qid = uuid4()
        with Session(get_engine()) as db, db.begin():
            db.add(
                AtlasStatQuery(
                    game_id=self.game,
                    version=5,
                    query_id=qid,
                    scope="Player",
                    category="Ranked_1v1",
                )
            )
        self.assertEqual(
            self.send(
                self.host, self.a, snapshot(self.a, self.b, version=5, ranked=True)
            ),
            "0",
        )
        self.assertEqual(
            self.query(self.host, version=5, queryid=qid, profileid=self.host_id)[1][
                "ELO_RANKED1V1"
            ],
            "1016",
        )
        self.assertEqual(self.query(self.host, version=5, queryid=uuid4()), ("102", {}))
        self.assertEqual(
            self.query(self.host, "GetTeamStats", version=5, queryid=qid), ("101", {})
        )

    def test_expired_session_and_invalid_match_rollback(self):
        self.assertEqual(
            self.send(self.host, self.a, snapshot(self.a, self.b, results=(0, 0))), "1"
        )
        self.assertEqual(self.query(self.host, "GetGameStats"), ("0", {}))
        with Session(get_engine()) as db, db.begin():
            own = db.get(AtlasConnection, self.a)
            assert own is not None
            self.assertIsNone(own.snapshot)
            login = db.get(WebSession, token_digest(self.host))
            assert login
            login.expires_at = datetime.now(UTC) - timedelta(seconds=1)
        self.assertEqual(self.send(self.host, self.a, snapshot(self.a, self.b)), "1")
        self.assertEqual(self.query(self.host), ("90", {}))

    def test_ranked_two_vs_two_and_independent_categories(self):
        qid = uuid4()
        with Session(get_engine()) as db, db.begin():
            third, _ = self.account(db)
            fourth, _ = self.account(db)
            db.add(
                AtlasStatQuery(
                    game_id=self.game,
                    version=5,
                    query_id=qid,
                    scope="Player",
                    category="Ranked_2v2",
                )
            )
        c, d = (
            UUID(self.submit(token, "SetReportIntention")["ccid"])
            for token in (third, fourth)
        )
        roster = b"".join(
            struct.pack(">16sI", cid.bytes, 0) for cid in (self.a, self.b, c, d)
        )
        results = struct.pack(">4I", 0, 1, 0, 1)
        qualifier = struct.pack(">HHb", 75, 2, 1)
        header = struct.pack(
            ">II16sII6H6I", 2, 5, bytes(16), 0, 1, 4, 0, 1, 0, 0, 0, 80, 64, 16, 5, 0, 0
        )
        report = sign(header + roster + bytes(64) + results + qualifier)
        self.assertEqual(self.send(self.host, self.a, report), "0")
        self.assertEqual(
            self.query(self.host, version=5, queryid=qid, profileid=self.peer_id)[1][
                "ELO_RANKED2V2"
            ],
            "984",
        )
        self.assertEqual(
            self.query(self.host, version=5, profileid=self.peer_id)[1]["ELO"], "1000"
        )

    def test_conflicting_reports_are_rejected_in_either_order(self):
        winner = snapshot(self.a, self.b)
        loss = snapshot(self.a, self.b, results=(1, 0))
        self.assertEqual(self.send(self.peer, self.b, loss), "0")
        self.assertEqual(self.send(self.host, self.a, winner), "1")
        self.assertEqual(self.query(self.host, "GetGameStats"), ("0", {}))
        self.assertEqual(self.send(self.host, self.a, loss), "0")

        self.sid = self.submit(self.host, "CreateSession")["csid"]
        host = UUID(self.submit(self.host, "SetReportIntention")["ccid"])
        peer = UUID(self.submit(self.peer, "SetReportIntention")["ccid"])
        self.assertEqual(self.send(self.host, host, snapshot(host, peer)), "0")
        self.assertEqual(
            self.send(self.peer, peer, snapshot(host, peer, results=(1, 0))), "1"
        )
        self.assertEqual(self.query(self.host, "GetGameStats"), ("0", {"GAMES": "2"}))

    def test_disabled_game_and_revoked_accounts_are_denied(self):
        with Session(get_engine()) as db, db.begin():
            user = db.get(Users, self.accounts[0])
            assert user
            user.banned = True
        self.assertEqual(self.send(self.host, self.a, snapshot(self.a, self.b)), "1")
        self.assertEqual(self.query(self.host), ("90", {}))
        with Session(get_engine()) as db, db.begin():
            game = db.get(Games, self.game)
            assert game
            game.disabled = True
        self.assertEqual(self.query(self.peer), ("90", {}))
