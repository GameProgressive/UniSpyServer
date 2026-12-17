from unittest import TestCase, skipUnless
from unittest.mock import patch

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

from backends.library.database.engine import get_engine
from backends.library.database.protocols.electronic_arts import (
    EaCncContent,
    EaCncLadderReports,
)
from backends.protocols.electronic_arts.command_and_conquer.handlers import (
    CNCOnlineHandler,
)
from backends.protocols.electronic_arts.command_and_conquer.requests import (
    CNCOnlineRequest,
)
from backends.protocols.electronic_arts.command_and_conquer_mangler.handlers import (
    CNCManglerHandler,
)
from backends.protocols.electronic_arts.command_and_conquer_mangler.requests import (
    CNCManglerRequest,
)
from core.contracts.gateway import Request
from core.settings import runtime_options
from frontends.electronic_arts.protocols.command_and_conquer_mangler.contracts import (
    wire as mangler,
)
from frontends.tests.electronic_arts.command_and_conquer.ea_cnc_fixtures import (
    BODY,
    report,
)
from tests.integration.support.protocol_helpers import in_session

run_cnc = in_session(CNCOnlineHandler, CNCOnlineRequest)
run_mangler = in_session(CNCManglerHandler, CNCManglerRequest)


class WireTests(TestCase):
    def test_mangler(self):
        packet = bytes.fromhex("003d5af04753000744446d60444444440c014444")

        def send(data: bytes):
            with Session() as db:
                return run_mangler(
                    db,
                    Request(
                        method="UDP",
                        body=data,
                        client_ip="203.0.113.7",
                        client_port=40000,
                        server_port=4321,
                    ),
                ).deliveries

        replies = send(packet)
        self.assertEqual(
            [(r.source_port, r.host, r.port) for r in replies],
            [(4321 + i, "203.0.113.7", 40000 + i) for i in range(4)],
        )
        body = replies[0].body
        self.assertEqual(body[8:17], bytes.fromhex("9c406d60cb0071072c"))
        self.assertEqual(body[:4], mangler.checksum(body[4:]))
        for bad in [packet[:-1], body, packet[:7] + b"x" + packet[8:]]:
            self.assertFalse(send(bad))
        from unittest.mock import Mock

        from frontends.tests.support.replay import adapted

        post = Mock()
        rejected = adapted(
            "CNCMangler", Request(method="UDP", body=packet + b"X"), post
        )
        self.assertEqual(rejected.status, 413)
        post.assert_not_called()
        single = packet[4:16] + b"\x2b\x00" + packet[18:]
        self.assertEqual(len(send(mangler.checksum(single) + single)), 1)


@skipUnless(
    runtime_options.get("UNISPY_TEST_POSTGRES") == "1", "requires disposable PostgreSQL"
)
class OnlineTests(TestCase):
    def setUp(self):
        self.db = self.enterContext(Session(get_engine()))

    def test_content_and_count(self):
        config = b"# published configuration\n" * 5
        modified = "Thu, 01 Jan 1970 00:00:00 GMT"
        for path, body in [
            ("servserv/GeneralsZH/config.txt", config),
            ("ccgenzh/count.txt", b"\\count\\12\n"),
            ("servserv/generals/config.txt", b"short"),
        ]:
            self.db.execute(
                pg.insert(EaCncContent)
                .values(
                    {
                        "path": sa.bindparam("p_path"),
                        "body": sa.bindparam("p_body"),
                        "last_modified": sa.bindparam("p_stamp"),
                    }
                )
                .execution_options(dml_strategy="orm"),
                {"p_path": path, "p_body": body, "p_stamp": modified},
            )
        req = Request(method="GET", path="/servserv/GeneralsZH/config.txt")
        self.assertEqual(run_cnc(self.db, req).body, config)
        req.method = "HEAD"
        resp = run_cnc(self.db, req)
        self.assertEqual(resp.body, b"")
        self.assertEqual(resp.headers["Last-Modified"], modified)
        self.assertEqual(resp.headers["Content-Length"], str(len(config)))
        req.method = "GET"
        req.path = "/servserv/generals/config.txt"
        self.assertEqual(run_cnc(self.db, req).status, 503)
        for path in [
            "/servserv/GeneralsZH/%2e%2e",
            "/ccgenzh/count.txt",
            "/servserv/GeneralsZH/other.txt",
        ]:
            req.path = path
            self.assertEqual(run_cnc(self.db, req).status, 404)
        req.path = "/software/launch/arcadecount2.dll"
        req.query = "svcname=ccgenzh"
        self.assertEqual(run_cnc(self.db, req).body, b"\\count\\12\n")
        req.query += "&svcname=ccgenzh"
        self.assertEqual(run_cnc(self.db, req).status, 400)

    @patch.dict(runtime_options, UNISPY_CNC_ONLINE_LADDER_GAME="ccgenzh")
    def test_persist_valid_bytes_only(self):
        request = Request(
            method="TCP", path="/ladder", client_ip="192.0.2.199", body=report(BODY)
        )
        self.assertTrue(run_cnc(self.db, request).close)
        request.body = request.body[:-1]
        self.assertEqual(run_cnc(self.db, request).status, 400)
        rows = self.db.execute(
            sa.select(EaCncLadderReports.gamename, EaCncLadderReports.body)
            .select_from(EaCncLadderReports)
            .where(EaCncLadderReports.source_ip == "192.0.2.199")
        ).all()
        self.assertEqual(rows, [("ccgenzh", report(BODY))])
