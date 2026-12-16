"""DWC GameStats2 wire compatibility and persistent PostgreSQL rankings."""

import base64
import hashlib
import os
import struct
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from backends.library.database.engine import get_engine
from backends.protocols.dwc.gamestats2.handlers import GameStats2Handler
from backends.protocols.dwc.gamestats2.requests import GameStats2Request
from core.contracts.dwc.http import Request, Response
from core.contracts.dwc.rankings import (
    Mode,
    Query,
    TitleKey,
    Upload,
)
from frontends.dwc.protocols.gamestats2.contracts.rankings import decode
from frontends.tests.support.protocol_helpers import in_session

handle = in_session(GameStats2Handler, GameStats2Request)


# Synthetic title, with a nontrivial modulus to exercise every cipher byte.
_SALT = b"A" * 20
_KEY = _SALT.decode() + "0001966100001a2b00fffffb89abcdef"
_ENV = "UNISPY_DWC_GAMESTATS2_"


def _packet(
    pid: int, value: int, params: bytes, *, v2=True, region=4, category=1
) -> str:
    data = struct.pack("<IIiI", region, category, value, len(params)) + params
    if v2:
        data = struct.pack("<I", len(data)) + data
    data = struct.pack("<I", pid) + data
    state = sum(data) % 65536 * 65537
    result = bytearray(struct.pack(">I", sum(data) ^ 0x89ABCDEF))
    for byte in data:
        state = (state * 0x19661 + 0x1A2B) % 0xFFFFFB
        result.append(byte ^ (state >> 16))
    return base64.urlsafe_b64encode(result).decode()


def _query(pid=20, mode=1, *, sort=1, limit=3, since=0, friends=(), **kwargs) -> str:
    values = (sort, since) if mode == 0 else (sort, limit, since, *friends)
    return _packet(pid, mode, struct.pack(f"<{len(values)}I", *values), **kwargs)


def _request(title: str, resource: str, query: str) -> Request:
    return Request(method="GET", path=f"/{title}/web/{resource}.asp", query=query)


class PacketTests(unittest.TestCase):
    def test_versions_and_limits(self):
        key = TitleKey.parse(_KEY)
        for v2 in (False, True):
            for score in (-2147483648, -1, 0, 2147483647):
                blob = b"p" * 764
                packet = _packet(5, score, blob, v2=v2, category=1000)
                self.assertEqual(
                    decode(key, "put2.asp" if v2 else "put.asp", 5, packet),
                    Upload(4, 1000, score, blob),
                )
            order = _query(5, 0, since=60, v2=v2)
            self.assertEqual(
                decode(key, "get2.asp" if v2 else "get.asp", 5, order),
                Query(4, 1, Mode.ORDER, True, 1, 60, []),
            )
        full = _query(5, 3, friends=range(1, 65), limit=65)
        decoded = decode(key, "get2.asp", 5, full)
        self.assertIsInstance(decoded, Query)
        assert isinstance(decoded, Query)
        self.assertEqual(len(decoded.friends), 63)
        self.assertNotIn(5, decoded.friends)

    def test_reject_corrupt_mismatched_and_oversized_packets(self):
        key = TitleKey.parse(_KEY)
        broken = bytearray(base64.urlsafe_b64decode(_query()))
        broken[-1] ^= 1
        for raw in (
            "???",
            "AQ==",
            base64.urlsafe_b64encode(broken).decode(),
            _query(10),
            _query(region=0),
            _query(category=1001),
            _query(v2=False),
            _query(sort=2),
            _query(limit=31),
            _query(mode=2, limit=1),
            _query(mode=3, limit=66),
            _query(mode=3, friends=range(65)),
            _query(mode=6),
            _packet(20, 0, bytes(4)),
            _packet(20, 1, bytes(9)),
        ):
            with self.subTest(raw=raw[:20]), self.assertRaises(ValueError):
                decode(key, "get2.asp", 20, raw)
        with self.assertRaises(ValueError):
            decode(key, "put2.asp", 20, _packet(20, 1, bytes(765)))
        for bad in ("x", "A" * 52 + "0", "A" * 20 + "G" * 32, "A" * 20 + "0" * 32):
            with self.assertRaises(ValueError):
                TitleKey.parse(bad)


@unittest.skipUnless(os.getenv("UNISPY_TEST_POSTGRES") == "1", "disposable PostgreSQL")
class RankingTests(unittest.TestCase):
    def setUp(self):
        self.db = self.enterContext(Session(get_engine()))
        self.title = "test" + uuid4().hex
        self.enterContext(
            patch.dict(
                os.environ,
                {
                    _ENV + "TITLES": "",
                    _ENV + "ADMIN_ALLOWED_IPS": "",
                    _ENV + "ENVIRONMENT": "production",
                    _ENV + "CHALLENGE_TTL_SECS": "120",
                },
            )
        )
        self.db.execute(
            text(
                "INSERT INTO dwc.gamestats2_titles (gamename, ranking_key) VALUES (:name, :key)"
            ),
            {"name": self.title.upper(), "key": _KEY},
        )

    def challenge(self, endpoint: str, pid: int) -> str:
        response = handle(
            self.db, _request(self.title, f"client/{endpoint}", f"pid={pid}")
        )
        self.assertEqual(response.status, 200, response.body)
        self.assertEqual(response.headers["Server"], "GSTPRDSTATSWEB2")
        self.assertEqual(response.headers["X-Powered-By"], "ASP.NET")
        self.assertRegex(response.body, rb"^[A-Za-z0-9]{32}$")
        return hashlib.sha1(_SALT + response.body).hexdigest()

    def exchange(
        self, endpoint: str, pid: int, packet: str, status: int = 200
    ) -> bytes:
        digest = self.challenge(endpoint, pid)
        request = _request(
            self.title,
            f"client/{endpoint}",
            f"pid={pid}&hash={digest.upper()}&data={packet}",
        )
        response = handle(self.db, request)
        self.assertEqual(response.status, status, response.body)
        if status != 200:
            return response.body
        raw = response.body[:-40]
        expected = hashlib.sha1(_SALT + base64.urlsafe_b64encode(raw) + _SALT)
        self.assertEqual(response.body[-40:], expected.hexdigest().encode())
        return raw

    def put(self, pid: int, score: int, blob: bytes = b"", *, v2=True, region=4):
        encoded = _packet(pid, score, blob, v2=v2, region=region)
        self.assertEqual(self.exchange("put2" if v2 else "put", pid, encoded), b"done")

    def test_all_six_ranking_modes(self):
        for pid, score in [(10, 100), (20, 90), (30, 80), (40, 70)]:
            self.put(pid, score)
        for mode, total, pids in [
            (0, 4, [20]),
            (1, 4, [10, 20, 30]),
            (2, 3, [20, 10, 30]),
            (3, 2, [20, 10, 30]),
            (4, 1, [20, 10]),
            (5, 2, [20, 30, 40]),
        ]:
            friends = [0, 10, 20, 10, 30] if mode == 3 else []
            raw = self.exchange("get2", 20, _query(mode=mode, friends=friends))
            self.assertEqual(struct.unpack_from("<III", raw), (mode, len(pids), total))
            rows = list(struct.iter_unpack("<IIiIII", raw[12:]))
            self.assertEqual([row[1] for row in rows], pids)
            self.assertEqual(rows[0][0], 0 if mode == 1 else 2)

    def test_empty_ranking_and_missing_player(self):
        for mode in (0, 1):
            self.assertEqual(
                self.exchange("get2", 20, _query(mode=mode)),
                struct.pack("<III", mode, 0, 0),
            )
        raw = self.exchange("get2", 20, _query(mode=3, limit=65, friends=[0] * 64))
        self.assertEqual(raw, struct.pack("<9I", 3, 1, 0, 1, 20, 0, 0xFFFFFFFF, 0, 0))

    def test_replace_and_filter_signed_scores_with_opaque_data(self):
        self.put(10, 1)
        self.put(10, -2147483648, b"abc", v2=False)
        self.put(20, 2147483647)
        self.put(30, 12, region=8)
        raw = self.exchange("get", 20, _query(sort=0, v2=False))
        self.assertEqual(struct.unpack_from("<III", raw), (1, 2, 2))
        self.assertEqual(
            struct.unpack_from("<IIiIII", raw, 12), (0, 10, -2147483648, 4, 0, 4)
        )
        self.assertEqual(raw[36:40], b"abc\0")
        self.assertEqual(struct.unpack_from("<i", raw, 48)[0], 2147483647)
        raw = self.exchange("get2", 20, _query(mode=2))
        self.assertEqual(struct.unpack_from("<I", raw, 40)[0], 10)
        self.db.execute(
            text(
                "UPDATE dwc.gamestats2_rankings SET updated_at = 0 WHERE title = :title AND pid = 10"
            ),
            {"title": self.title},
        )
        self.assertEqual(len(self.exchange("get2", 20, _query(since=2))), 36)

    def test_admin_export_and_region_ban(self):
        def csv(query="") -> Response:
            request = _request(self.title, "admin/getcsv", query)
            request.headers["x-forwarded-for"] = "192.0.2.11"
            return handle(self.db, request)

        self.put(10, 777, b"player-data")
        self.put(20, 7)
        self.assertEqual(csv().status, 403)
        os.environ[_ENV + "ADMIN_ALLOWED_IPS"] = "192.0.2.11"
        self.assertEqual(csv().status, 403)
        os.environ[_ENV + "ADMIN_ALLOWED_IPS"] = "127.0.0.1"
        reply = csv(
            "pid=10&sort=1&region=4&category=1&since=2020-01-01-00-00-00&limit=1"
        )
        self.assertEqual(reply.status, 200)
        self.assertTrue(reply.body.startswith(b"10\t1\t4 "))
        self.assertTrue(reply.body.endswith(b"\t777\tcGxheWVyLWRhdGE=\r\n"))
        for bad in (
            "limit=5001",
            "category=1001",
            "sort=2",
            "since=never",
            "region=0",
            "pid=-1",
        ):
            self.assertEqual(csv(bad).status, 400)
        self.db.execute(
            text(
                "INSERT INTO dwc.gamestats2_bans (title,pid,region_mask) VALUES (:title,10,4)"
            ),
            {"title": self.title},
        )
        self.assertEqual(len(csv().body.splitlines()), 1)
        self.assertEqual(len(self.exchange("get2", 20, _query())), 36)
        self.exchange("get2", 10, _query(10), 403)
        self.exchange("put2", 10, _packet(10, 33, b""), 403)
        self.put(10, 33, region=8)

    def test_expiry_endpoint_binding_and_failed_proof_consumption(self):
        def submit(endpoint: str, digest: str) -> int:
            return handle(
                self.db,
                _request(
                    self.title,
                    f"client/{endpoint}",
                    f"pid=20&hash={digest}&data={_query()}",
                ),
            ).status

        initial = self.challenge("get2", 20)
        self.assertEqual(submit("get", initial), 403)
        self.assertEqual(submit("get2", initial), 200)
        self.assertEqual(submit("get2", initial), 403)
        correct = self.challenge("get2", 20)
        self.assertEqual(submit("get2", "bad"), 403)
        self.assertEqual(submit("get2", correct), 403)
        expired = self.challenge("get2", 20)
        self.db.execute(
            text(
                "UPDATE dwc.gamestats2_challenges SET expires_at = 0 WHERE title=:title"
            ),
            {"title": self.title},
        )
        self.assertEqual(submit("get2", expired), 403)
        self.exchange("get2", 20, "!!!", 400)

    def test_case_insensitive_catalog_disabled_and_environment_override(self):
        endpoint = _request(self.title, "client/get2", "pid=1")
        self.assertEqual(handle(self.db, endpoint).status, 200)
        self.db.execute(
            text(
                "UPDATE dwc.gamestats2_titles SET enabled=false WHERE lower(gamename)=:title"
            ),
            {"title": self.title},
        )
        self.assertEqual(handle(self.db, endpoint).status, 404)
        os.environ[_ENV + "TITLES"] = f"{self.title.upper()}:{_KEY}"
        self.assertEqual(handle(self.db, endpoint).status, 200)
        os.environ[_ENV + "TITLES"] += f",{self.title}:{_KEY}"
        self.assertEqual(handle(self.db, endpoint).status, 500)

    def test_reject_unexpected_http_and_hide_storage_failures(self):
        request = _request(self.title, "client/get2", "pid=1")
        for field, value, status in [
            ("query", "pid=4294967296", 400),
            ("query", "pid=5&hash=bad", 400),
            ("query", "invalid=1&" * 40, 400),
            ("method", "POST", 405),
            ("path", "/invalid", 404),
        ]:
            self.assertEqual(
                handle(self.db, request.model_copy(update={field: value})).status,
                status,
            )
        with patch.object(
            self.db, "scalar", side_effect=SQLAlchemyError("private exception")
        ):
            reply = handle(self.db, request)
            self.assertEqual(reply.status, 500)
            self.assertNotIn(b"private exception", reply.body)
            self.assertLess(len(reply.body), 128)
        self.assertEqual(handle(self.db, request).status, 200)

    def test_unsigned_pid_and_region_and_deterministic_ties(self):
        for pid in (0xFFFFFFFF, 10, 20):
            self.put(pid, -10, region=0x80000000)
        pid = 0xFFFFFFFF
        top = self.exchange("get2", pid, _query(pid, region=0xFFFFFFFF))
        self.assertEqual(
            [row[1] for row in struct.iter_unpack("<IIiIII", top[12:])], [10, 20, pid]
        )
        order = self.exchange("get2", pid, _query(pid, mode=0, region=0xFFFFFFFF))
        self.assertEqual(
            struct.unpack_from("<IIiI", order, 12), (1, pid, -10, 0x80000000)
        )

    def test_concurrent_challenge_has_only_one_winner(self):
        digest = self.challenge("get2", 20)
        self.db.commit()
        try:
            request = _request(
                self.title, "client/get2", f"pid=20&hash={digest}&data={_query()}"
            )

            def send(_):
                with Session(get_engine()) as db, db.begin():
                    return handle(db, request).status

            with ThreadPoolExecutor(max_workers=3) as pool:
                self.assertEqual(sorted(pool.map(send, range(3))), [200, 403, 403])
        finally:
            self.db.execute(
                text("DELETE FROM dwc.gamestats2_challenges WHERE title=:title"),
                {"title": self.title},
            )
            self.db.execute(
                text("DELETE FROM dwc.gamestats2_titles WHERE lower(gamename)=:title"),
                {"title": self.title},
            )
            self.db.commit()
