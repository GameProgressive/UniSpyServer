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
from backends.protocols.gamespy.web_services.data import issue_session, token_digest
from backends.routers.gamespy import atlas, web_services
from core.configs import CONFIG
from core.settings import runtime_options
from frontends.gamespy.library.network.backend_client import backend
from frontends.gamespy.library.network.http_data import HttpData
from frontends.gamespy.protocols.web_services.applications.client import Client
from frontends.gamespy.protocols.web_services.modules.atlas.aggregates.enums import (
    NAMESPACE,
)
from frontends.tests.gamespy.web_services.atlas.atlas_scoring_fixtures import (
    sign,
    snapshot,
)

SUBMIT = "/ATLAS/SubmissionService/2.0/SubmissionService.asmx"
STATS = "/ATLAS/DataService/2.0/StatisticsService.svc"


@unittest.skipUnless(
    runtime_options.get("UNISPY_TEST_POSTGRES") == "1", "requires disposable PostgreSQL"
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
        return issue_session(db, self.game, profile.id, uuid4().hex), profile.id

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

    def test_certificate_dime(self):
        import hashlib
        import time

        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import padding, rsa

        from frontends.gamespy.protocols.web_services.modules.auth.certificate import (
            server_data,
        )
        from frontends.verification.certificate import (
            signed_data,
        )

        signer = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        peer = rsa.generate_private_key(
            public_exponent=65537, key_size=1024
        ).private_numbers()
        secret = peer.d.to_bytes(128)
        cert = {
            "length": "0",
            "version": "1",
            "partnercode": "0",
            "namespaceid": "0",
            "userid": str(self.accounts[0]),
            "profileid": str(self.host_id),
            "expiretime": str(int(time.time()) + 300),
            "profilenick": "test",
            "uniquenick": "test",
            "cdkeyhash": "",
            "peerkeymodulus": peer.public_numbers.n.to_bytes(128).hex(),
            "peerkeyexponent": "010001",
            "serverdata": server_data(secret),
        }
        cert["signature"] = signer.sign(
            signed_data(cert), padding.PKCS1v15(), hashes.MD5()
        ).hex()
        proof = hashlib.md5(secret.lstrip(b"\0")).hexdigest()
        fields = "".join(f"<{k}>{v}</{k}>" for k, v in cert.items())

        def record(flags, kind, name, media, data):
            header = struct.pack(
                ">BBHHHI", flags, kind, 0, len(name), len(media), len(data)
            )
            return header + b"".join(
                item + bytes(-len(item) % 4) for item in (name, media, data)
            )

        from pathlib import Path
        from tempfile import TemporaryDirectory
        from cryptography.hazmat.primitives import serialization
        from core.settings import runtime_options

        key = Path(self.enterContext(TemporaryDirectory())) / "public.pem"
        key.write_bytes(
            signer.public_key().public_bytes(
                serialization.Encoding.PEM,
                serialization.PublicFormat.SubjectPublicKeyInfo,
            )
        )
        self.enterContext(patch.dict(runtime_options, UNISPY_AUTH_PUBLIC_KEY=str(key)))
        for challenge, expected in (("00" * 16, "1"), (proof, "0")):
            body = f'<Envelope><Body><SubmitReport xmlns="http://gamespy.net/competition/"><certificate>{fields}</certificate><proof>{challenge}</proof><csid>{self.sid}</csid><ccid>{self.a}</ccid><authoritative>1</authoritative><gameid>{self.game}</gameid></SubmitReport></Body></Envelope>'.encode()
            packet = record(
                12, 32, b"cid:id0", b"http://schemas.xmlsoap.org/soap/envelope/", body
            ) + record(10, 16, b"report", b"application/bin", snapshot(self.a, self.b))
            client = Client.__new__(Client)
            client.is_log_raw = True
            client.server_config = CONFIG.servers["WebServices"]
            client.connection = Mock(remote_ip="127.0.0.1", remote_port=1024)
            client.connection.handler.path = (
                "/CompetitionService/CompetitionService.asmx"
            )
            client.connection.handler.headers = {"Content-Type": "application/dime"}
            client.logger = Mock()
            client.crypto = None
            client._log_prefix = ""
            client.on_received(packet)
            client.connection.send.assert_called_once()
            reply = ET.fromstring(client.connection.send.call_args.args[0].body)
            self.assertEqual(reply.findtext(".//{*}result"), expected)
            query = (
                f"<request><gameid>{self.game}</gameid><version>7</version>"
                f"<authcertificate>{fields}</authcertificate><authproof>{challenge}</authproof>"
                f"<parameters><parameter><name>profileid</name><value>{self.host_id}</value>"
                "</parameter></parameters></request>"
            )
            stats = self.exchange(STATS, self.host, "GetPlayerStats", query)
            self.assertEqual(
                stats.findtext(".//{*}number"), "90" if expected == "1" else "0"
            )
        self.assertEqual(
            self.query(self.host, profileid=self.host_id)[1]["ELO"], "1016"
        )

    def test_xml_provisional(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        directory = self.enterContext(TemporaryDirectory())
        self.enterContext(
            patch.object(CONFIG.gamespy.atlas, "rules_directory", directory)
        )
        path = Path(directory) / f"{self.game}-7.xml"
        xml = '<Atlas><Ruleset xmlSchemaVersion="3" version="7"><Category id="1" name="Overall"/><Stat id="1" categoryId="1" scope="Player" type="int" name="ELO" defaultValue="1200"/>'
        for i, (name, value) in enumerate(
            [
                ("ELO_K_FACTOR", 16),
                ("ELO_SCALE", 400),
                ("ELO_PROVISIONAL_K_FACTOR", 64),
                ("ARENA_PROVISIONAL_STATUS", 1),
            ],
            2,
        ):
            xml += f'<Stat id="{i}" scope="Static" type="int" name="{name}" defaultValue="{value}"/>'
        xml += (
            '<Rule statId="1" operation="StandardELO">'
            + "".join(f'<InputStat statId="{i}"/>' for i in range(1, 6))
            + '<OutputStat statId="1"/></Rule></Ruleset></Atlas>'
        )
        xml = xml.replace(
            "</Ruleset>",
            '<Stat id="6" name="WINS" scope="Player" categoryId="1" type="int"/><Rule statId="6" operation="Add"><InputStat statId="6"/><InputConstant value="2"/><OutputStat statId="6"/></Rule></Ruleset>',
        )
        path.write_text(xml.replace("StandardELO", "Unknown"))
        self.assertEqual(self.send(self.host, self.a, snapshot(self.a, self.b)), "1")
        path.write_text(xml)
        self.assertEqual(self.send(self.host, self.a, snapshot(self.a, self.b)), "0")
        self.assertEqual(
            self.query(self.host, profileid=self.host_id)[1]["ELO"], "1232"
        )
        self.sid = self.submit(self.host, "CreateSession")["csid"]
        a, b = (
            UUID(self.submit(token, "SetReportIntention")["ccid"])
            for token in (self.host, self.peer)
        )
        self.assertEqual(self.send(self.host, a, snapshot(a, b)), "0")
        self.assertEqual(
            self.query(self.host, profileid=self.host_id)[1]["ELO"], "1239"
        )
        self.assertEqual(self.query(self.host, profileid=self.host_id)[1]["WINS"], "4")

    def forward(self, url, **kwargs):
        self.assertNotIn("<soap:", str(kwargs["json"]))
        self.assertNotIn("<Envelope", str(kwargs["json"]))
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
        client.is_log_raw = True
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

    def test_ffa_placement_rollback_and_replay(self):
        with Session(get_engine()) as db, db.begin():
            third, _ = self.account(db)
        c = UUID(self.submit(third, "SetReportIntention")["ccid"])
        roster = b"".join(cid.bytes + bytes(4) for cid in (self.a, self.b, c))
        header = struct.pack(
            ">II16sII6H6I",
            2,
            7,
            bytes(16),
            0,
            3,
            3,
            0,
            0,
            3,
            0,
            0,
            60,
            48,
            12,
            0,
            24,
            0,
        )

        def payload(places):
            keys = b"".join(struct.pack(">HHHB", 1, 23, 3, 1) + p for p in places)
            return sign(header + roster + bytes(60) + keys)

        with patch.dict(
            runtime_options, UNISPY_ATLAS_FFA_PLACE_KEYS=f"{self.game}:7:23"
        ):
            self.assertEqual(
                self.send(self.host, self.a, payload([b"1", b"1", b"3"])), "1"
            )
            report = payload([b"1", b"3", b"2"])
            for _ in range(2):
                self.assertEqual(self.send(self.host, self.a, report), "0")
            self.assertEqual(
                self.query(self.host, profileid=self.peer_id)[1]["ELO"], "984"
            )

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
