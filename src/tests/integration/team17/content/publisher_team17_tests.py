"""Team17 transactional publication and exact GET/HEAD lookup."""

import json
import unittest

import sqlalchemy as sa
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backends.library.database.engine import get_engine
from backends.library.database.protocols.team17 import Team17Titles
from backends.protocols.team17 import content
from backends.protocols.team17.content.handlers import Team17Handler
from backends.protocols.team17.content.requests import Team17Request
from core.contracts.gateway import Request
from core.settings import runtime_options
from frontends.team17.protocols.content.contracts.publication import prepare_bytes
from tests.integration.support.protocol_helpers import in_session

run_content = in_session(Team17Handler, Team17Request)


_TITLE = {"title_key": "test-title", "display_name": "Test"}
_RESOURCE = {
    "title_key": "test-title",
    "host": "content.example.test",
    "path": "motd",
    "body_base64": "AAEC/w==",
    "content_type": "application/octet-stream",
    "cache_control": "max-age=10",
}


class CatalogTests(unittest.TestCase):
    def test_normalization(self):
        for host in ("EXAMPLE.COM.", "example.com:80", " example.com.:8113 "):
            self.assertEqual(content.normalize_host(host), "example.com")
        self.assertEqual(content.normalize_host("[::1]:80"), "::1")
        self.assertEqual(content.normalize_path(" motd "), "/motd")
        self.assertEqual(content.normalize_path(""), "/")
        for invalid in ("", "example.com:port", "bad host", "[::1]other"):
            with self.assertRaises(ValueError):
                content.normalize_host(invalid)

    def test_reject_invalid_entries_before_writing(self):
        for override in (
            {"body": "also text"},
            {"body_base64": None},
            {"body_base64": "!!!"},
            {"content_type": "text\r\nX-Test: bad"},
            {"cache_control": "\x00"},
        ):
            with self.assertRaises(ValueError):
                raw = json.dumps({"resources": [{**_RESOURCE, **override}]}).encode()
                content.Resource(**prepare_bytes(raw).resources[0]).record()
        with Session() as db, self.assertRaises(ValueError):
            content.publish_catalog(db, b" " * (16 * 1024**2 + 1))


@unittest.skipUnless(
    runtime_options.get("UNISPY_TEST_POSTGRES") == "1", "disposable PostgreSQL"
)
class Team17DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.db = self.enterContext(Session(get_engine()))

    def publish(self, titles=(), resources=(), *, replace=False):
        data = json.dumps({"titles": titles, "resources": resources}).encode()
        content.publish_catalog(
            self.db, prepare_bytes(data).model_dump_json().encode(), replace=replace
        )

    def get(self, path="/motd", host="CONTENT.EXAMPLE.TEST:80", method="GET"):
        headers = {"host": host} if host else {}
        return run_content(
            self.db,
            Request(method=method, path=path, headers=headers, query="ignored=1"),
        )

    def test_defaults_and_host_boundaries(self):
        for path in (
            "/gamespy/web/motd/1073/english",
            "/gamespy/wormsforts/motd/70/english",
        ):
            response = self.get(path, "WWW.TEAM17.COM:80")
            self.assertEqual(response.body, b"Welcome to UniSpy.\r\n")
            self.assertEqual(
                response.headers["Content-Type"], "text/plain; charset=windows-1252"
            )
            self.assertEqual(self.get(path, "team17.com").status, 404)
            self.assertEqual(self.get(path + "/", "www.team17.com").status, 404)
        self.assertEqual(self.get(host="").status, 400)
        self.assertEqual(self.get(method="POST").status, 405)

    def test_seed_replace_and_disable(self):
        self.publish([_TITLE], [_RESOURCE])
        disabled = {**_TITLE, "enabled": False}
        replacement = {**_RESOURCE, "body_base64": None, "body": "New\r\n"}
        conflict = {**_RESOURCE, "title_key": "absent", "path": "/motd"}
        self.publish([disabled], [replacement, conflict])
        self.assertEqual(self.get().body, b"\0\1\2\xff")
        self.assertEqual(self.get(method="HEAD").body, b"")
        self.assertEqual(
            self.get(method="HEAD").headers,
            {
                "Content-Length": "4",
                "Content-Type": "application/octet-stream",
                "Cache-Control": "max-age=10",
            },
        )
        self.publish(
            resources=[replacement, {**replacement, "path": "/"}], replace=True
        )
        self.assertEqual(self.get().body, b"New\r\n")
        self.publish([disabled], replace=True)
        self.assertEqual(self.get().status, 404)
        self.publish([_TITLE], [{**replacement, "enabled": False}], replace=True)
        self.assertEqual(self.get().status, 404)
        self.assertEqual(self.get("/").body, b"New\r\n")

    def test_duplicate_publication_and_rollback(self):
        with self.assertRaises(ValueError):
            self.publish([_TITLE, _TITLE], replace=True)
        with self.assertRaises(ValueError):
            self.publish(
                [_TITLE],
                [
                    _RESOURCE,
                    {**_RESOURCE, "host": "CONTENT.EXAMPLE.TEST:8113", "path": "/motd"},
                ],
                replace=True,
            )
        batch = [{**_RESOURCE, "path": f"/batch/{i}"} for i in range(1001)]
        with self.assertRaises(IntegrityError):
            self.publish([_TITLE], [*batch, {**_RESOURCE, "title_key": "missing"}])
        self.assertIsNone(
            self.db.scalar(
                sa.select(Team17Titles.title_key)
                .select_from(Team17Titles)
                .where(Team17Titles.title_key == sa.literal("test-title"))
            )
        )
        self.assertEqual(self.get("/batch/0").status, 404)
        self.publish([_TITLE], [_RESOURCE])
        self.assertEqual(self.get().status, 200)
