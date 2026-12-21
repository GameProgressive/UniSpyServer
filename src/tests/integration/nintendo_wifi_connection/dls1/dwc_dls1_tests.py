"""DLS1 content publication and download against real PostgreSQL and NAS."""

import base64
import json
import secrets
import time
import unittest
from unittest.mock import patch
from urllib.parse import urlencode

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

from backends.library.database.engine import get_engine
from backends.library.database.protocols.nintendo_wifi_connection import DwcDls1Content
from backends.protocols.nintendo_wifi_connection.dls1.handlers import DLS1Handler
from backends.protocols.nintendo_wifi_connection.dls1.requests import DLS1Request
from backends.protocols.nintendo_wifi_connection.nintendo_authentication_server.handlers import (
    NASHandler,
)
from backends.protocols.nintendo_wifi_connection.nintendo_authentication_server.requests import (
    NASRequest,
)
from frontends.nintendo_wifi_connection.library.form import (
    decode_dwc_form,
    encode_dwc_form,
)
from core.contracts.nintendo_wifi_connection.http import Request, Response
from core.settings import runtime_options
from tests.integration.support.protocol_helpers import in_session

run_nas = in_session(NASHandler, NASRequest)
run_dls1 = in_session(DLS1Handler, DLS1Request)


@unittest.skipUnless(
    runtime_options.get("UNISPY_TEST_POSTGRES") == "1", "disposable PostgreSQL"
)
class Dls1Tests(unittest.TestCase):
    def setUp(self):
        token = secrets.token_urlsafe(32)
        self.headers = {
            "authorization": f"Bearer {token}",
            "content-type": "application/json",
        }
        self.enterContext(
            patch.dict(
                runtime_options,
                {
                    "UNISPY_DLS1_INTERNAL_TOKEN": token,
                    "UNISPY_DLS1_ENVIRONMENT": "development",
                    "UNISPY_DLS1_REQUIRE_TITLE_POLICY": "false",
                    "UNISPY_DLS1_PUBLIC_URL": "",
                },
            )
        )
        self.db = self.enterContext(Session(get_engine()))

    def admin(self, endpoint: str, **fields) -> Response:
        body = json.dumps({"gamecd": "TEST", **fields}).encode()
        return run_dls1(
            self.db,
            Request(
                method="POST",
                path="/internal/dls1/" + endpoint,
                body=body,
                headers=self.headers,
            ),
        )

    def publish(self, name: str, payload: bytes, **fields):
        publication = {
            "filename": name,
            "attrs": ["a", "", ""],
            "description": "Gift",
            "body_base64": base64.b64encode(payload).decode(),
        }
        self.assertEqual(self.admin("content", **{**publication, **fields}).status, 204)

    def download(self, action: str, **fields) -> Response:
        return run_dls1(
            self.db,
            Request(
                method="POST",
                path="/download",
                headers={"host": "dl.example:8091"},
                body=urlencode({"gamecd": "test", "action": action, **fields}).encode(),
            ),
        )

    def test_publish_list_paginate_replace_and_withdraw(self):
        now = int(time.time())
        self.publish("future", b"x", starts_at=now + 60)
        self.publish("past", b"x", ends_at=now - 60)
        self.publish("gift2", b"hello", attrs=["a", "w", "2"])
        self.publish("gift1", b"\xfe\x00")
        self.assertEqual(self.download("count", num=1, offset=1).body, b"2")
        self.assertEqual(self.download("count", attr2="w").body, b"1")
        self.assertEqual(self.download("count", attr3="1").body, b"0")
        self.assertEqual(
            self.download("list", offset=1, num=1).body, b"gift2\tGift\ta\tw\t2\t5\r\n"
        )
        self.assertEqual(self.download("list", num=0).body, b"\r\n")
        self.assertEqual(self.download("list", offset=3).body, b"\r\n")
        response = self.download("contents", contents="gift1", attr1="a")
        self.assertEqual(response.body, b"\xfe\x00")
        self.assertEqual(
            response.headers["Content-Disposition"], 'attachment; filename="gift1"'
        )
        self.assertEqual(response.headers["Content-Type"], "application/x-dsdl")
        self.assertEqual(response.headers["X-DLS-Host"], "http://dl.example:8091/")
        for name in ("../gift1", "future", "past", ""):
            self.assertEqual(self.download("contents", contents=name).status, 404)
        self.assertEqual(
            self.download("contents", contents="gift1", attr1="missing").status, 404
        )
        self.publish("gift1", b"replace", gamecd="test")
        self.assertEqual(self.download("contents", contents="gift1").body, b"replace")
        delete = Request(
            method="DELETE",
            path="/internal/dls1/content/TEST/gift1",
            headers=self.headers,
        )
        self.assertEqual(run_dls1(self.db, delete).status, 204)
        self.assertEqual(self.download("contents", contents="gift1").status, 404)

    def test_large_list_streaming_and_upload_limits(self):
        i = (
            sa.func.generate_series(sa.literal(1), sa.literal(302))
            .table_valued("i")
            .render_derived()
        )
        self.db.execute(
            pg.insert(DwcDls1Content)
            .from_select(
                [
                    "environment",
                    "gamecd",
                    "filename",
                    "description",
                    "attr1",
                    "attr2",
                    "attr3",
                    "body",
                ],
                sa.select(
                    sa.literal("development"),
                    sa.literal("TEST"),
                    sa.func.lpad(
                        sa.cast(i.c.i, sa.Text), sa.literal(3), sa.literal("0")
                    ),
                    sa.literal("Gift"),
                    sa.literal(""),
                    sa.literal(""),
                    sa.literal(""),
                    sa.literal(b"x"),
                ).select_from(i),
                include_defaults=False,
            )
            .execution_options(dml_strategy="orm")
        )
        self.assertEqual(self.download("count").body, b"302")
        self.assertEqual(len(self.download("list").body.splitlines()), 302)
        self.assertEqual(
            self.download("list", offset=300, num=8).body,
            b"301\tGift\t\t\t\t1\r\n302\tGift\t\t\t\t1\r\n",
        )
        body = b"x" * (3 * 1024**2)
        self.publish("maximum", body)
        invalid = self.admin(
            "content",
            filename="maximum",
            attrs=["", "", ""],
            description="Gift",
            body_base64=base64.b64encode(body + b"x").decode(),
        )
        self.assertEqual(invalid.status, 400)
        self.assertEqual(self.download("contents", contents="maximum").body, body)

    def test_require_policy_passcode_environment_and_host(self):
        self.publish("gift", b"ok")
        self.assertEqual(
            self.admin(
                "policies",
                selection_mode="standard",
                force_single_count=True,
                password="passcode",
            ).status,
            204,
        )
        self.assertEqual(self.download("count").status, 403)
        self.assertEqual(
            self.download("contents", contents="gift", passwd="wrong").status, 403
        )
        self.assertEqual(
            self.download("count", attr1="absent", passwd="passcode").body, b"1"
        )
        runtime_options["UNISPY_DLS1_ENVIRONMENT"] = "production"
        runtime_options["UNISPY_DLS1_PUBLIC_URL"] = "https://dl.example/downloads///"
        response = self.download("count")
        self.assertEqual(response.body, b"0")
        self.assertEqual(
            response.headers["X-DLS-Host"], "https://dl.example/downloads/"
        )
        runtime_options["UNISPY_DLS1_REQUIRE_TITLE_POLICY"] = "true"
        self.assertEqual(self.download("count", passwd="passcode").status, 403)
        self.assertEqual(
            self.admin(
                "policies",
                selection_mode="standard",
                force_single_count=False,
                enabled=False,
            ).status,
            204,
        )
        self.assertEqual(self.download("list").status, 403)

    def test_auth_before_parse_and_invalid_inputs(self):
        req = Request(method="POST", path="/internal/dls1/content", body=b"broken")
        self.assertEqual(run_dls1(self.db, req).status, 401)
        for change in (
            {"filename": "../bad"},
            {"filename": "x\tname"},
            {"description": "\n"},
            {"description": "d" * 137},
            {"attrs": ["x" * 11, "", ""]},
            {"attrs": []},
            {"body_base64": "??"},
            {"starts_at": 9, "ends_at": 2},
            {"starts_at": 2**63},
            {"gamecd": "BAD"},
        ):
            with self.subTest(change=change):
                record = {
                    "filename": "gift",
                    "description": "Gift",
                    "attrs": ["", "", ""],
                    "body_base64": "eA==",
                }
                self.assertEqual(
                    self.admin("content", **{**record, **change}).status, 400
                )
        self.assertEqual(self.download("count").body, b"0")
        self.assertEqual(self.download("", gamecd="").status, 400)
        self.assertEqual(self.download("contents", contents="\x00").status, 400)
        runtime_options.pop("UNISPY_DLS1_INTERNAL_TOKEN")
        self.assertEqual(run_dls1(self.db, req).status, 404)

    def test_routes_bad_encoding_and_unknown_actions(self):
        for method, path, expected in (
            ("GET", "/", 200),
            ("GET", "/download", 405),
            ("GET", "/missing", 404),
            ("POST", "/internal/dls1/content", 415),
            ("DELETE", "/internal/dls1/content/TEST/%2F", 400),
        ):
            request = Request.model_validate(
                {
                    "method": method,
                    "path": path,
                    "headers": {"authorization": self.headers["authorization"]},
                }
            )
            self.assertEqual(run_dls1(self.db, request).status, expected)
        request = Request(
            method="POST", path="/download", body=b"gamecd=TEST&action=\xff"
        )
        self.assertEqual(run_dls1(self.db, request).status, 400)
        self.assertEqual(self.download("unknown").body, b"")
        runtime_options["UNISPY_DLS1_ENVIRONMENT"] = "invalid"
        self.assertEqual(self.download("count").status, 503)

    def test_nas_service_locator_selects_by_console_day(self):
        password = secrets.token_hex(16)

        def account(**fields):
            request = Request(
                method="POST",
                path="/ac",
                body=encode_dwc_form({"passwd": password, **fields}),
            )
            return decode_dwc_form(run_nas(self.db, request).body)

        userid = account(action="acctcreate")["userid"]
        self.assertEqual(
            self.admin(
                "policies", selection_mode="token_date_single", force_single_count=True
            ).status,
            204,
        )
        self.publish("gift2", b"b")
        self.publish("gift1", b"a")
        for day, expected in [
            ("240101120000", b"gift1"),
            ("240102120000", b"gift2"),
            ("240103120000", b"gift1"),
        ]:
            token = account(
                action="svcloc", userid=userid, gamecd="TEST", svc="9000", devtime=day
            )["token"]
            self.assertEqual(
                self.download("list", token=token, num=0, offset=8).body,
                expected + b"\tGift\ta\t\t\t1\r\n",
            )
        self.assertIn(
            self.download("list", token="unknown").body.partition(b"\t")[0],
            [b"gift1", b"gift2"],
        )
