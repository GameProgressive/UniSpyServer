"""Crysis 2 webdata compatibility and transactional telemetry tests."""

import hashlib
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from urllib.parse import urlencode
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session

from backends.library.database.engine import get_engine
from backends.protocols.ea.crysis2 import telemetry, webdata
from backends.protocols.ea.crysis2.handlers import Crysis2Handler
from backends.protocols.ea.crysis2.requests import Crysis2Request
from core.contracts.gateway import Request
from frontends.ea.protocols.crysis2.contracts import crysis
from frontends.ea.protocols.crysis2.contracts import crysis_codec as codec
from frontends.tests.support.protocol_helpers import in_session

handle = in_session(Crysis2Handler, Crysis2Request)


_PATH = "/~steven/telemetry/filestore.php"


class CodecTests(unittest.TestCase):
    def test_unkeyed_wire_vector(self):
        expected = bytes.fromhex(
            "26fea192d674b254dc37e00bf06bd146282d6eefbd7a9448d2a7ef6f99794f07ab544f30"
        )
        xml = b"<PlaylistRSS/>\n"
        self.assertEqual(codec.protect(xml, level=0), expected)
        self.assertEqual(codec.unprotect(expected, b"", b"", len(xml)), xml)

    def test_keyed_wire_vector(self):
        expected = bytes.fromhex(
            "9b18adc638903f28c001e60526503ecc21dfac16cd09ba4981cb5b3aa45e8c7a59"
        )
        key, salt = bytes(range(37)), b"x" * 37
        self.assertEqual(codec.protect(b"<datapatch/>", key, salt, level=0), expected)
        self.assertEqual(codec.unprotect(expected, key, salt, 1024), b"<datapatch/>")

    def test_encoding_failures(self):
        packed = codec.protect(bytes(10000))
        with self.assertRaises(ValueError):
            codec.unprotect(packed, b"", b"", 1024)
        for item in (packed[:-1], packed[:16], packed + b"x"):
            with self.assertRaises(ValueError):
                codec.unprotect(item, b"", b"", 1 << 20)
        raw = codec._stream(packed, b"")[:-16]
        for data in (raw[:-1], raw + b"x", b"\xff"):
            # Even a correctly signed envelope has to contain one exact stream.
            packet = codec._stream(data + hashlib.md5(data).digest(), b"")
            with self.assertRaises(ValueError):
                codec.unprotect(packet, b"", b"", 1 << 20)

    def test_datapatch_generation(self):
        expected = b'<datapatch patchid="1">\n  <cvarpatch>\n    <cvar name="x" value="a=b&amp;&lt;&gt;&quot;"/>\n  </cvarpatch>\n</datapatch>\n'
        self.assertEqual(webdata._datapatch(' x = a=b&<>",,'), expected)
        for invalid in ("a", "b=", "a b=1", "=1"):
            with self.assertRaises(ValueError):
                webdata._datapatch(invalid)

    def test_identity(self):
        fields = {"session2": "a", "client": "bc", "platform": "pc", "filename": "x"}
        first = telemetry._identity(fields, False)
        for key in fields:
            self.assertNotEqual(
                first, telemetry._identity({**fields, key: "different"}, False)
            )
        self.assertNotEqual(first, telemetry._identity(fields, True))
        self.assertNotEqual(
            first,
            telemetry._identity({**fields, "session2": "ab", "client": "c"}, False),
        )


def _upload(client: str, body: bytes, **params):
    query = urlencode(
        {
            "filename": "log",
            "client": client,
            "session2": "s",
            "platform": "pc",
            "isserver": "false",
            "append": "1",
            **params,
        }
    )
    return Request(
        method="POST",
        path=_PATH,
        body=body,
        query=query,
        client_ip="::1",
        headers={"content-type": "application/octet-stream"},
    )


@unittest.skipUnless(os.getenv("UNISPY_TEST_POSTGRES") == "1", "disposable PostgreSQL")
class CrysisDatabaseTests(unittest.TestCase):
    def setUp(self):
        self.db = self.enterContext(Session(get_engine()))
        self.enterContext(
            patch.dict(
                os.environ,
                UNISPY_CRYSIS2_MAX_UPLOAD_BYTES="8",
                UNISPY_CRYSIS2_DATAPATCH_CVARS="",
                UNISPY_CRYSIS2_DATAPATCH_KEY_HEX="12" * 37,
                UNISPY_CRYSIS2_DATAPATCH_SALT_HEX="34" * 37,
                UNISPY_CRYSIS2_ANTICHEAT_KEY_HEX="56" * 37,
                UNISPY_CRYSIS2_ANTICHEAT_SALT_HEX="78" * 37,
            )
        )
        self.client = uuid4().hex

    def get(self, name):
        return handle(self.db, Request(method="GET", path="/webdata/pc/" + name))

    def save(self, name, data):
        self.db.execute(
            text("INSERT INTO ea.crysis2_webdata(name,body) VALUES (:n,:b)"),
            {"n": name, "b": data},
        )

    def test_default_manifest_and_aliases(self):
        self.assertEqual(
            self.get("rss-English.xml").body, self.get("rss-German.xml").body
        )
        self.assertIn(b"permissions", self.get("permissions.xml").body)
        self.assertEqual(
            self.get("playlists.xml").body, self.get("playlists.szxml").body
        )
        self.assertEqual(
            codec.unprotect(self.get("variants.xml").body, b"", b"", 40000),
            b"<VariantsRSS/>",
        )
        for missing in (
            "anticheatconfig.szxml",
            "rss-..xml",
            "datapatch.xml",
            "../x",
            "mycrysistos-English.sztxt",
        ):
            self.assertEqual(self.get(missing).status, 404)
        self.assertEqual(handle(self.db, Request(method="GET", path=_PATH)).status, 405)

    def test_publication_envelopes(self):
        cases = (
            ("mycrysistos-Spanish.txt", b"VERSION: 1\r\nText"),
            ("playlists.xml", b"<PlaylistRSS/>"),
            ("variants.xml", b"<VariantsRSS/>"),
            ("datapatch.xml", b'<datapatch patchid="1"/>'),
            ("anticheatconfig.xml", b"<AntiCheatConfig/>"),
        )
        for name, payload in cases:
            target = name.replace(".", ".sz")
            self.save(name, payload)
            result = self.get(target)
            self.assertEqual(result.headers["Cache-Control"], "no-cache")
            self.assertEqual(
                codec.unprotect(result.body, *crysis._material(target), 1 << 20),
                payload,
            )
        self.assertEqual(
            self.get("mycrysistos-Spanish.txt"), self.get("mycrysistos-Spanish.sztxt")
        )
        self.save("playlists.szxml", codec.protect(b"<PlaylistRSS/>"))
        self.assertEqual(self.get("playlists.xml").status, 503)

    def test_generated_and_packed_override(self):
        os.environ["UNISPY_CRYSIS2_DATAPATCH_CVARS"] = "x=2"
        material = crysis._material("datapatch.szxml")
        self.assertEqual(
            self.get("datapatch.szxml").body,
            codec.protect(webdata._datapatch("x=2"), *material, level=0),
        )
        override = codec.protect(b"<datapatch/>", *material)
        self.save("datapatch.szxml", override)
        self.assertEqual(self.get("datapatch.szxml").body, override)
        del os.environ["UNISPY_CRYSIS2_DATAPATCH_KEY_HEX"]
        self.assertEqual(self.get("datapatch.szxml").status, 503)

    def test_manifest_limit(self):
        for number in range(64):
            self.save(f"rss-L{number}.xml", webdata._DEFAULTS["rss-English.xml"])
        self.assertEqual(self.get("rss-L63.xml").status, 200)
        self.save("permissions.xml", b"<permissions/>")
        self.assertEqual(self.get("permissions.xml").status, 503)

    def test_invalid_content(self):
        for name, content in (
            ("rss-English.xml", b'<feed xmlns="http://www.w3.org/2005/Atom"/>'),
            ("mycrysistos-X.txt", b"VERSION: 0\nTerms"),
            ("permissions.xml", b"<permissions/>".ljust(1537)),
            ("variants.xml", b"<PlaylistRSS/>"),
            ("playlists.xml", b"<!DOCTYPE foo><PlaylistRSS/>"),
            ("anticheatconfig.szxml", codec.protect(b"<AntiCheatConfig/>")),
        ):
            self.save(name, content)
            self.assertEqual(self.get(name).status, 503)

    def test_concurrent_append(self):
        def store(counter: int):
            with Session(get_engine()) as db, db.begin():
                return handle(db, _upload(self.client, bytes([counter]))).status

        with ThreadPoolExecutor(max_workers=5) as workers:
            statuses = list(workers.map(store, range(12)))
        self.assertEqual((statuses.count(200), statuses.count(413)), (8, 4))
        row = self.db.execute(
            text("""
            SELECT f.file_id, f.payload, count(*) AS n FROM ea.crysis2_telemetry_files f
            JOIN ea.crysis2_telemetry_uploads u USING(file_id)
            WHERE metadata->>'client'=:client GROUP BY f.file_id
        """),
            {"client": self.client},
        ).one()
        self.assertEqual((row.n, len(set(bytes(row.payload)))), (8, 8))
        self.db.execute(
            text("DELETE FROM ea.crysis2_telemetry_uploads WHERE file_id=:i"),
            {"i": row.file_id},
        )
        self.db.execute(
            text("DELETE FROM ea.crysis2_telemetry_files WHERE file_id=:i"),
            {"i": row.file_id},
        )
        self.db.commit()

    def test_telemetry_history_and_stream(self):
        for path in telemetry.UPLOAD_PATHS:
            packet = _upload(self.client, b"\x00\xff", isstream="TRUE", tags="binary")
            self.assertEqual(
                handle(self.db, packet.model_copy(update={"path": path})).status, 200
            )
        self.assertEqual(handle(self.db, _upload(self.client, b"123")).status, 413)
        self.assertEqual(
            bytes(
                self.db.scalar(text("SELECT payload FROM ea.crysis2_telemetry_files"))
            ),
            b"\x00\xff" * 3,
        )
        self.assertEqual(
            handle(self.db, _upload(self.client, b"x", append="false")).status, 200
        )
        self.assertEqual(
            bytes(
                self.db.scalar(text("SELECT payload FROM ea.crysis2_telemetry_files"))
            ),
            b"x",
        )
        rows = (
            self.db.execute(text("SELECT metadata FROM ea.crysis2_telemetry_uploads"))
            .scalars()
            .all()
        )
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r["remote_ip"] == "::1" for r in rows))
        self.assertEqual(sum(r["is_stream"] for r in rows), 3)

    def test_bad_inputs_do_not_create_files(self):
        for params in (
            {"isserver": "on"},
            {"isstream": "2"},
            {"append": ""},
            {"filename": "\0"},
            {"filename": "x" * 1025},
        ):
            self.assertEqual(
                handle(self.db, _upload(self.client, b"abc", **params)).status, 400
            )
        self.assertEqual(handle(self.db, _upload(self.client, bytes(9))).status, 413)
        self.assertEqual(
            self.db.scalar(text("SELECT count(*) FROM ea.crysis2_telemetry_files")), 0
        )
