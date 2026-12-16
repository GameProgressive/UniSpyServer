"""Underground checksums, content catalogues and durable vault review."""

import json
import os
import struct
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
from frontends.tests.support.protocol_helpers import in_session

handle = in_session(TonyHawkHandler, TonyHawkRequest)


_FILE = b"\x00\xffNative data\r\n--boundary-prefix\r\n"
_HEADERS = {"content-type": "multipart/form-data; boundary=boundary", "host": wire.HOST}
_KINDS = {
    "cap": (
        "levels",
        {
            "width": b"58",
            "height": b"58",
            "num_pieces": b"100",
            "num_gaps": b"1",
            "num_goals": b"2",
            "theme": b"1",
            "tod_script": b"0x1234",
        },
        b"58x58:100:1:2:1:4660:",
    ),
    "cas": ("skaters", {"is_male": b"1"}, b"1:"),
    "cag": ("goals", {"num_goals": b"12"}, b"12:"),
    "cat": ("tricks", {"score": b"1200"}, b"1200:"),
}


def _fields(kind="cap"):
    return {
        "filetype": kind.encode(),
        "player": b"Ren\xe9",
        "uniqueid": b"test-client",
        "description": b"Created by the test client",
        "checksum": str(wire.checksum(_FILE)).encode(),
        **_KINDS[kind][1],
    }


def _request(kind="cap", duplicate=None, **updates):
    fields = {**_fields(kind), **updates}
    body = bytearray()
    for key, value in [*fields.items(), ("filetype", duplicate or kind.encode())]:
        body.extend(
            f'--boundary\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n'.encode()
        )
        body.extend(value + b"\r\n")
    body.extend(
        b'--boundary\r\nContent-Disposition: form-data; name="filename"; filename="My Park"\r\nContent-Type: application/octet-stream\r\n\r\n'
    )
    body.extend(_FILE + b"\r\n--boundary--\r\n")
    return Request(method="POST", path=wire.UPLOAD, headers=_HEADERS, body=bytes(body))


class WireTests(unittest.TestCase):
    def test_checksum_and_motds(self):
        for data, expected in (
            (b"parks", 0x5BE5569F),
            (b"skaters", 0x07364EA1),
            (b"tricks", 0x1E26FD3E),
            (b"goals", 0x38DBE1D0),
            (b"", 0),
        ):
            self.assertEqual(wire.checksum(data), expected)
        self.assertEqual(wire.checksum(b"A/B"), wire.checksum(b"a\\b"))
        self.assertEqual(
            wire.motd("thug", "Welcome to UniSpy."), b"2039516426 0 Welcome to UniSpy."
        )
        for message in ("A", "AB", "ABC", "ABCD"):
            tail = b"\x01\x02\x03"
            packet = bytes(b ^ 0x6D for b in wire.motd("thug2", message, tail=tail))
            checksum, size = struct.unpack("<II", packet[:8])
            self.assertEqual(checksum, wire.checksum(packet[8:]))
            self.assertEqual(size, len(packet) - 8)
            self.assertTrue(packet[8:].startswith(message.encode() + b"\0"))
            self.assertEqual(packet[8 + ((len(message) + 4) & ~3) :], tail)
        for args in (
            ("thug", "x" * 1024, 0, b""),
            ("thug2", "x", 0, bytes(25600)),
            ("thug", "x\n", 0, b""),
        ):
            with self.assertRaises(ValueError):
                wire.motd(*args)

    def test_lossless_console_text(self):
        for data in (bytes(range(256)), "é\ue000☃".encode(), b"Ren\xe9"):
            self.assertEqual(wire._encode(wire._decode(data)), data)
        self.assertEqual(wire._encode("a☃", 3), b"a")
        self.assertEqual(wire._encode(wire._decode(b"a\xffb"), 2), b"a\xff")

    def test_upload_parsing(self):
        for kind in _KINDS:
            fields, name, data = wire.multipart(
                _HEADERS["content-type"], _request(kind).body
            )
            self.assertEqual((fields, name, data), (_fields(kind), b"My Park", _FILE))
            item = wire.Upload.parse(fields, name, data)
            self.assertIn(
                _KINDS[kind][2], item.listing("x", published=True, size=len(_FILE))
            )
        good = _request().body
        for bad in (
            good[:-5],
            good + good,
            _request(duplicate=b"cat").body,
            b"",
            good.replace(b"name=", b"bad="),
        ):
            with self.assertRaises(ValueError):
                wire.multipart(_HEADERS["content-type"], bad)

    def test_reject_invalid_uploads(self):
        for update in (
            {"description": b"bad:field"},
            {"player": b"bad\n"},
            {"height": b"10000"},
            {"num_pieces": b"-1"},
            {"unknown": b"0"},
            {"checksum": b"1"},
            {"tod_script": b"12"},
        ):
            with self.assertRaises(ValueError):
                wire.Upload.parse({**_fields(), **update}, b"Park", _FILE)
        for name in (b"", b"../outside", b"a\\b", b".".rjust(26, b"x")):
            with self.assertRaises(ValueError):
                wire.Upload.parse(_fields(), name, _FILE)
        for body in (b"", bytes(wire.MAX_FILE + 1)):
            with self.assertRaises(ValueError):
                wire.Upload.parse(
                    {**_fields(), "checksum": str(wire.checksum(body)).encode()},
                    b"Park",
                    body,
                )


@unittest.skipUnless(os.getenv("UNISPY_TEST_POSTGRES") == "1", "disposable PostgreSQL")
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
