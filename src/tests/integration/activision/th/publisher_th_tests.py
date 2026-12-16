from core.settings import runtime_options
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote_from_bytes

from sqlalchemy import text
from sqlalchemy.orm import Session

from backends.library.database.engine import get_engine
from backends.protocols.activision.th import catalog
from backends.protocols.activision.th.handlers import TonyHawkHandler
from backends.protocols.activision.th.requests import TonyHawkRequest
from core.contracts.gateway import Request
from frontends.activision.protocols.th.contracts import wire
from frontends.tests.activision.th.publisher_th_fixtures import _FILE, _KINDS, _request
from tests.integration.support.protocol_helpers import in_session

handle = in_session(TonyHawkHandler, TonyHawkRequest)


@unittest.skipUnless(
    runtime_options.get("UNISPY_TEST_POSTGRES") == "1", "disposable PostgreSQL"
)
class VaultDatabaseTests(unittest.TestCase):
    def setUp(self):
        self.db = self.enterContext(Session(get_engine()))
        self.base = Path(self.enterContext(TemporaryDirectory()))

    def publish(self, **data):
        path = self.base / "catalog.json"
        path.write_text(json.dumps(data))
        catalog.publish_catalog(self.db, path)

    def get(self, path, host=wire.HOST, ip="127.0.0.1", method="GET"):
        return handle(
            self.db,
            Request(method=method, path=path, client_ip=ip, headers={"host": host}),
        )

    def test_hosts_and_defaults(self):
        self.assertEqual(
            self.get("/motd.txt", "WWW.THUGONLINE.COM:80").body,
            wire.motd("thug", "Welcome to UniSpy."),
        )
        self.assertEqual(
            self.get("/motd.dat", wire.HOST2).body,
            wire.motd("thug2", "Welcome to UniSpy."),
        )
        self.assertEqual(self.get("/motd.dat").status, 404)
        self.assertEqual(self.get("/levels/dir_list.txt").body, b"Community\r\n")
        for host in (
            wire.HOST + ".invalid",
            wire.HOST + ":bad",
            wire.HOST + ":80:81",
            "localhost",
        ):
            self.assertEqual(self.get("/motd.txt", host).status, 404)
        for path in (
            "/../secret",
            "/%2e%2e/secret",
            "/faces/%2f../secret",
            "/faces/%5csecret",
            "/faces/%00secret",
            "//secret",
            "/faces//secret",
        ):
            self.assertEqual(self.get(path).status, 400)

    def test_review_precedes_publication(self):
        reviewer = "192.0.2.11"
        self.db.execute(
            text("INSERT INTO activision.th_reviewers VALUES (:ip)"), {"ip": reviewer}
        )
        for kind, (root, _, columns) in _KINDS.items():
            self.assertEqual(handle(self.db, _request(kind)).body, b"OK\r\n")
            path = f"/{root}/"
            pending = path + "uploads.txt"
            community = path + "Community/"
            self.assertEqual(self.get(community + "dir_list.txt").body, b"")
            self.assertEqual(self.get(pending).status, 404)
            row = self.get(pending, ip=reviewer).body
            filename = row.split(b":")[0].decode()
            self.assertRegex(filename, rf"^[0-9a-f]{{16}}\.{kind}$")
            self.assertTrue(row.endswith(b"Created by the test \r\n"))
            self.assertEqual(self.get(path + filename).status, 404)
            self.assertEqual(self.get(community + filename, ip=reviewer).status, 404)
            self.assertEqual(
                self.get(path + quote_from_bytes(row[:-2]), ip=reviewer).body, _FILE
            )
            self.db.execute(
                text(
                    "UPDATE activision.th_uploads SET published=true WHERE root=:root AND filename=:file"
                ),
                {"root": root, "file": filename},
            )
            self.assertEqual(self.get(pending, ip=reviewer).body, b"")
            listed = self.get(community + "dir_list.txt")
            self.assertIn(b":My Park:Ren\xe9:" + columns, listed.body)
            self.assertEqual(self.get(community + filename).body, _FILE)
            self.assertEqual(
                self.get(path + filename).headers["X-Content-Type-Options"], "nosniff"
            )

    def test_quota_and_rate_per_peer(self):
        self.db.execute(
            text("""UPDATE activision.th_publication_settings SET
            upload_quota_files=1,upload_quota_bytes=:limit,uploads_per_minute=2"""),
            {"limit": len(_FILE)},
        )
        self.assertEqual(handle(self.db, _request()).status, 200)
        self.assertEqual(handle(self.db, _request("cat")).status, 507)
        self.assertEqual(handle(self.db, _request()).status, 429)
        self.db.execute(
            text(
                """UPDATE activision.th_publication_settings SET upload_quota_files=10"""
            )
        )
        other = _request().model_copy(update={"client_ip": "::1"})
        self.assertEqual(handle(self.db, other).status, 507)
        self.db.execute(
            text(
                "UPDATE activision.th_upload_rate SET started_at=now()-interval '61 seconds'"
            )
        )
        self.assertEqual(handle(self.db, _request(checksum=b"1")).status, 400)
        self.assertEqual(
            self.db.scalar(text("SELECT count(*) FROM activision.th_uploads")), 1
        )

    def test_catalogue_and_republication(self):
        self.assertEqual(handle(self.db, _request()).status, 200)
        self.db.execute(text("UPDATE activision.th_uploads SET published=true"))
        (self.base / "file.bin").write_bytes(_FILE)
        vault = {"root": "levels", "filetype": "cap"}
        asset = {
            "host": wire.HOST,
            "file": "file.bin",
            "path": "/levels/Added/dir_list.txt",
        }
        self.publish(
            vaults=[vault],
            assets=[asset],
            motds=[
                {
                    "host": wire.HOST2,
                    "path": "/motd.dat",
                    "format": "thug2",
                    "message": "Test",
                    "payload_file": "file.bin",
                }
            ],
        )
        self.assertEqual(
            self.get("/levels/dir_list.txt").body, b"Added\r\nCommunity\r\n"
        )
        self.assertEqual(self.get(asset["path"]).body, _FILE)
        self.assertEqual(
            self.get("/motd.dat", wire.HOST2).body,
            wire.motd("thug2", "Test", tail=_FILE),
        )
        self.assertEqual(self.get("/motd.txt").status, 404)
        self.assertTrue(self.get("/levels/Community/dir_list.txt").body)
        for bad in (
            {"vaults": [vault, vault]},
            {"assets": [asset, asset]},
            {"vaults": [vault], "assets": [{**asset, "path": "/levels/uploads.txt"}]},
            {"assets": [{**asset, "file": "../file.bin"}]},
            {"uploads_per_minute": 0},
        ):
            with self.assertRaises(ValueError):
                self.publish(**bad)
        self.assertEqual(self.get(asset["path"]).body, _FILE)
        self.publish()
        self.assertEqual(handle(self.db, _request()).status, 503)
