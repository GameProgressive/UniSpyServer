"""WiiApp publication, path validation and HTTP cache compatibility."""

from core.settings import runtime_options
import base64
import hashlib
import json
import secrets
import unittest
from unittest.mock import patch

from sqlalchemy.orm import Session

from backends.library.database.engine import get_engine
from backends.protocols.nintendo_wifi_connection.wapp.handlers import WAPPHandler
from backends.protocols.nintendo_wifi_connection.wapp.requests import WAPPRequest
from core.contracts.nintendo_wifi_connection.http import Request, Response
from tests.integration.support.protocol_helpers import in_session

run_wapp = in_session(WAPPHandler, WAPPRequest)


_PATH = "/address/078.alas"
_MODIFIED = "Sun, 06 Sep 2026 12:00:00 GMT"
_OLDER = "Sat, 05 Sep 2026 12:00:00 GMT"
_NEWER = "Mon, 07 Sep 2026 12:00:00 GMT"


@unittest.skipUnless(
    runtime_options.get("UNISPY_TEST_POSTGRES") == "1", "disposable PostgreSQL"
)
class WappTests(unittest.TestCase):
    def setUp(self):
        token = secrets.token_urlsafe(32)
        self.enterContext(
            patch.dict(runtime_options, {"UNISPY_WAPP_INTERNAL_TOKEN": token})
        )
        self.headers = {
            "authorization": f"Bearer {token}",
            "content-type": "application/json; charset=UTF-8",
        }
        self.db = self.enterContext(Session(get_engine()))

    def publish(self, payload: bytes, **fields) -> Response:
        data = {
            "path": _PATH,
            "body_base64": base64.b64encode(payload).decode(),
            **fields,
        }
        return run_wapp(
            self.db,
            Request(
                method="POST",
                path="/internal/wapp/assets",
                headers=self.headers,
                body=json.dumps(data).encode(),
            ),
        )

    def read(
        self,
        path: str = _PATH,
        *,
        head: bool = False,
        headers: dict[str, str] | None = None,
    ) -> Response:
        return run_wapp(
            self.db,
            Request(method="HEAD" if head else "GET", path=path, headers=headers or {}),
        )

    def test_missing_and_published_assets(self):
        for path in (
            _PATH,
            "/announce/049/1/4.bin",
            "/eula/049/en.html",
            "/094/voting.bin",
        ):
            self.assertEqual(
                self.read(path, headers={"if-none-match": "*"}).status, 404
            )
            self.assertEqual(self.publish(b"x\xff\x00", path=path).status, 204)
            response = self.read(path)
            self.assertEqual(response.body, b"x\xff\x00")
            self.assertEqual(response.headers["Server"], "WiiApp")
            self.assertEqual(
                response.headers["Content-Type"], "application/octet-stream"
            )
            self.assertEqual(response.headers["Content-Length"], "3")
        self.assertEqual(
            self.publish(
                b"ok", path="eula/049/en.html", content_type="text/html; charset=utf-8"
            ).status,
            204,
        )
        response = self.read("/eula/049/en.html")
        self.assertEqual(response.body, b"ok")
        self.assertEqual(response.headers["Content-Type"], "text/html; charset=utf-8")

    def test_invalid_publications_leave_original_intact(self):
        self.assertEqual(
            self.publish(b"old", last_modified="Sunday, 06-Sep-26 12:00:00 GMT").status,
            204,
        )
        for bad in (
            "/address/../x",
            "/address/./x",
            "/a\\b",
            "/a\x00b",
            "/a\nx",
            "x" * 241,
        ):
            self.assertEqual(self.publish(b"new", path=bad).status, 400)
        self.assertEqual(self.read("/%2E%2E/address/078.alas").status, 404)
        self.assertEqual(self.publish(b"new", last_modified="invalid").status, 400)
        self.assertEqual(self.publish(b"new", body_base64="??").status, 400)
        self.assertEqual(self.publish(b"").status, 400)
        response = self.read()
        self.assertEqual(response.body, b"old")
        self.assertEqual(response.headers["Last-Modified"], _MODIFIED)
        self.assertEqual(
            self.publish(b"new", content_type="text/plain\r\nExtra: header").status, 204
        )
        self.assertEqual(
            self.read().headers["Content-Type"], "application/octet-stream"
        )

    def test_publishing_requires_operator_authentication(self):
        req = Request(method="POST", path="/internal/wapp/assets", body=b"{")
        self.assertEqual(run_wapp(self.db, req).status, 401)
        self.headers["authorization"] = "Bearer other"
        self.assertEqual(self.publish(b"secret").status, 401)
        runtime_options.pop("UNISPY_WAPP_INTERNAL_TOKEN")
        self.assertEqual(self.publish(b"secret").status, 404)
        self.assertEqual(self.read().status, 404)

    def test_conditional_get_and_head(self):
        self.assertEqual(self.publish(b"old", last_modified=_MODIFIED).status, 204)
        tag = '"' + hashlib.sha256(b"old").hexdigest() + '"'
        cases = (
            (None, None, 200),
            (tag, None, 304),
            ("W/" + tag, None, 304),
            ("*", None, 304),
            ('"other,tag", W/' + tag, None, 304),
            (", , " + tag + ", ,", None, 304),
            ('"é", ' + tag, None, 304),
            (tag + ", invalid", None, 200),
            ('"unclosed,' + tag, None, 200),
            ("*, " + tag, None, 200),
            (tag + tag, None, 200),
            (None, "Fri, 06 Sep 2026 12:00:00 GMT", 200),
            ('"other"', _NEWER, 200),
            ("", _NEWER, 200),
            (tag, "invalid", 304),
            (None, _OLDER, 200),
            (None, _MODIFIED, 304),
            (None, _NEWER, 304),
            (None, "invalid", 200),
            (None, _MODIFIED + ", " + _NEWER, 200),
        )
        for head in (True, False):
            for tags, since, status in cases:
                with self.subTest(head=head, tags=tags, since=since):
                    headers = {}
                    if tags is not None:
                        headers["if-none-match"] = tags
                    if since is not None:
                        headers["if-modified-since"] = since
                    response = self.read(head=head, headers=headers)
                    self.assertEqual(response.status, status)
                    self.assertEqual(response.headers["ETag"], tag)
                    self.assertEqual(response.headers["Last-Modified"], _MODIFIED)
                    self.assertEqual(
                        response.body, b"old" if not head and status == 200 else b""
                    )
                    if status == 200:
                        self.assertEqual(response.headers["Content-Length"], "3")

        self.assertEqual(self.publish(b"new", last_modified=_NEWER).status, 204)
        for validator in ({"if-none-match": tag}, {"if-modified-since": _MODIFIED}):
            self.assertEqual(self.read(headers=validator).body, b"new")
