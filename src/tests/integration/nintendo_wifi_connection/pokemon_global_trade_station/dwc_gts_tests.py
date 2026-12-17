import secrets
import struct
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest.mock import patch
from urllib.parse import urlencode

import sqlalchemy as sa
from sqlalchemy import text
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

from backends.library.database.engine import get_engine
from backends.library.database.protocols.nintendo_wifi_connection import (
    DwcGtsHistory,
    DwcGtsPending,
    DwcGtsProfiles,
    DwcGtsRecords,
    DwcPkmnWrapperTokens,
)
from backends.protocols.nintendo_wifi_connection import (
    pokemon_global_trade_station as gts,
)
from backends.protocols.nintendo_wifi_connection import pokemon as tokens
from backends.protocols.nintendo_wifi_connection.pokemon_global_trade_station import (
    battle,
)
from backends.protocols.nintendo_wifi_connection.pokemon_global_trade_station.handlers import (
    PokemonGTSHandler,
)
from backends.protocols.nintendo_wifi_connection.pokemon_global_trade_station.requests import (
    PokemonGTSRequest,
)
from core.contracts.nintendo_wifi_connection.http import Request, Response
from core.settings import runtime_options
from frontends.nintendo_wifi_connection.library import pokemon
from tests.integration.support.protocol_helpers import in_session

run_gts = in_session(PokemonGTSHandler, PokemonGTSRequest)


_KEYS = {4: "synthetic-title-four", 5: "synthetic-title-five"}
_PREFIX = {4: "/pokemondpds/", 5: "/syachi2ds/web/"}
_OK = b"\x01\x00"
_REFUSED = b"\x02\x00"
_SEARCH = struct.pack("<H6B", 25, 3, 10, 40, 0, 10, 49)


def _packet(
    generation: int, offered: int, wanted: int, marker: int, target: int | None = None
) -> bytes:
    data = bytearray(432 if generation == 5 else (296 if target is not None else 292))
    data[0] = marker
    struct.pack_into("<HBBHBBB", data, 0xEC, offered, 1, 20, wanted, 3, 1, 100)
    data[0x11E if generation == 4 else 0x120] = 49
    if target is not None:
        struct.pack_into("<I", data, 292 if generation == 4 else 296, target)
    return bytes(data)


@unittest.skipUnless(
    runtime_options.get("UNISPY_TEST_POSTGRES") == "1", "disposable PostgreSQL"
)
class GtsTests(unittest.TestCase):
    def setUp(self):
        self.db = self.enterContext(Session(get_engine()))
        self.enterContext(
            patch.dict(
                runtime_options,
                {
                    "UNISPY_PKMN_GTS_GEN4_KEY": _KEYS[4],
                    "UNISPY_PKMN_GTS_GEN5_KEY": _KEYS[5],
                    "UNISPY_PKMN_GTS_INFO_MODE": "available",
                    "UNISPY_PKMN_GTS_RESULT_MODE": "normal",
                    "UNISPY_PKMN_GTS_WRAPPER_TOKEN_TTL_SECS": "300",
                },
            )
        )
        runtime_options.pop("UNISPY_PKMN_GTS_FLED_AFTER_SECS", None)

    def request(self, path: str, query: str) -> Response:
        return run_gts(self.db, Request(method="GET", path=path, query=query))

    def signed(self, gen: int, pid: int, path: str, body: bytes) -> str:
        challenge = self.request(path, f"pid={pid}")
        self.assertEqual(challenge.status, 200)
        self.assertRegex(challenge.body, rb"^[0-9a-f]{32}$")
        return urlencode(
            {
                "pid": pid,
                "hash": pokemon.sign_token(_KEYS[gen], challenge.body.decode()).upper(),
                "data": pokemon.encode_payload(pid, body),
            }
        )

    def call(
        self, gen: int, pid: int, action: str, body: bytes = b"", status: int = 200
    ) -> bytes:
        if "/" not in action:
            action = "worldexchange/" + action
        path = _PREFIX[gen] + action + ".asp"
        self.assertTrue(gts.matches(path))
        response = self.request(path, self.signed(gen, pid, path, body))
        self.assertEqual(response.status, status)
        if status == 200:
            self.assertEqual(
                response.headers["Content-Type"], "application/octet-stream"
            )
        return response.body

    def test_wrapper_path_binding_replay_and_expiry(self):
        info = _PREFIX[4] + "worldexchange/info.asp"
        other = _PREFIX[4] + "worldexchange/get.asp"
        self.assertEqual(self.request(info, "").body, b"error: pid            ")
        self.assertEqual(
            self.request(info, "pid=8&hash=0").body, b"error: data length    "
        )
        self.assertEqual(self.request(info, "pid=4294967296").status, 400)
        self.assertEqual(self.request(info, "pid=8&pid=9").status, 400)
        self.assertEqual(self.request(other + "x", "pid=8").status, 404)
        q = self.signed(4, 8, info, b"")
        self.assertEqual(self.request(other, q).body, b"error: token not found")
        self.assertEqual(self.request(info, q).body, _OK)
        self.assertEqual(self.request(info, q).body, b"error: token not found")
        q = self.signed(4, 8, info, b"")
        self.assertEqual(
            self.request(info, q.replace("hash=", "hash=bad")).body,
            b"error: incorrect hash ",
        )
        self.assertEqual(self.request(info, q).body, b"error: token not found")
        q = self.signed(4, 8, info, b"")
        self.db.execute(
            sa.update(DwcPkmnWrapperTokens)
            .values({"expires_at": 0})
            .where(DwcPkmnWrapperTokens.pid == sa.literal(8))
            .execution_options(synchronize_session=False)
        )
        self.assertEqual(self.request(info, q).body, b"error: token expired  ")
        runtime_options.pop("UNISPY_PKMN_GTS_GEN4_KEY")
        self.assertEqual(self.request(info, "pid=8").status, 503)

    def test_profile_and_policy(self):
        for gen in (4, 5):
            profile = bytes(98) + b"\xff\xff"
            result = self.call(gen, 43, "common/setProfile", profile)
            self.assertEqual(result, struct.pack("<II", 0, 2 if gen == 4 else 0))
            self.assertEqual(self.call(gen, 43, "info"), _OK)
            self.assertEqual(self.call(gen, 43, "battletower/info"), _OK)
            self.call(gen, 43, "common/setProfile", b"", 400)
        self.assertEqual(
            self.db.scalar(
                sa.select(sa.func.count())
                .select_from(DwcGtsProfiles)
                .where(
                    sa.and_(
                        (DwcGtsProfiles.pid == sa.literal(43)),
                        DwcGtsProfiles.body.is_not(None),
                    )
                )
            ),
            2,
        )
        runtime_options["UNISPY_PKMN_GTS_INFO_MODE"] = "maintenance"
        self.assertEqual(self.call(4, 1, "info"), b"\x06\x00")
        runtime_options["UNISPY_PKMN_GTS_INFO_MODE"] = "busy"
        self.assertEqual(self.call(5, 1, "battletower/info"), b"\x07\x00")
        runtime_options["UNISPY_PKMN_GTS_RESULT_MODE"] = "generic-error"
        self.assertEqual(self.call(4, 1, "result"), b"\x0e\x00")

    def test_round_trip_both_generations(self):
        for gen in (4, 5):
            with self.subTest(generation=gen):
                owner = 0xFFFFFFFF
                post = _packet(gen, 25, 133, 0xA1)
                offer = _packet(gen, 133, 25, 0xB2, owner)
                prefix = b"" if gen == 4 else _OK
                self.assertEqual(self.call(gen, owner, "post", post), _OK)
                self.assertEqual(self.call(gen, owner, "result"), b"\x05\x00")
                self.assertEqual(self.call(gen, owner, "post_finish", bytes(8)), _OK)
                self.assertEqual(self.call(gen, owner, "post", post), b"\x0e\x00")
                self.assertEqual(
                    self.call(gen, owner, "delete"),
                    b"\x03\x00" if gen == 4 else b"\x05\x00",
                )
                self.assertEqual(self.call(gen, owner, "result"), b"\x04\x00")
                stored = self.call(gen, owner, "get")
                self.assertEqual(len(stored), 292 if gen == 4 else 296)
                self.assertEqual(stored[0x108:0x10C], bytes([255]) * 4)
                self.assertEqual(self.call(gen, owner, "search", _SEARCH), prefix)
                self.assertEqual(self.call(gen, 12, "exchange", offer), _REFUSED)
                self.assertEqual(
                    self.call(gen, 12, "search", _SEARCH[:7] + b"\x02"), prefix
                )
                self.assertEqual(self.call(gen, 12, "search", _SEARCH), prefix + stored)
                self.assertEqual(
                    self.call(gen, 12, "exchange", _packet(gen, 133, 24, 1, owner)),
                    b"\x0c\x00",
                )
                self.assertEqual(self.call(gen, 12, "exchange", offer), stored)
                self.assertEqual(self.call(gen, owner, "return"), _REFUSED)
                self.assertEqual(self.call(gen, 15, "search", _SEARCH), prefix)
                self.assertEqual(self.call(gen, 15, "exchange", offer), _REFUSED)
                self.assertEqual(self.call(gen, 12, "exchange_finish", bytes(8)), _OK)
                self.assertEqual(
                    self.call(gen, 12, "exchange_finish", bytes(8)), _REFUSED
                )
                received = self.call(gen, owner, "result")
                self.assertEqual(received[0], 0xB2)
                self.assertEqual(received[0xEC:0x100], stored[0xEC:0x100])
                self.assertNotEqual(received[0x100:0x108], bytes(8))
                self.assertEqual(received[0x121 if gen == 4 else 0x123], 1)
                self.assertEqual(self.call(gen, owner, "return"), _REFUSED)
                self.assertEqual(self.call(gen, owner, "delete"), _OK)
                self.assertEqual(self.call(gen, owner, "get"), b"\x05\x00")
        self.assertEqual(
            self.db.scalar(
                sa.select(sa.func.count())
                .select_from(DwcGtsHistory)
                .where(DwcGtsHistory.pid == sa.literal(4294967295.0))
            ),
            6,
        )

    def test_expiry_cancellation_and_bad_inputs(self):
        for action in ("post", "search", "post_finish", "exchange", "exchange_finish"):
            self.call(4, 50, action, b"", 400)
        self.call(4, 50, "search", bytes(8), 400)
        self.assertEqual(self.call(4, 50, "post", bytes(292)), b"\x0c\x00")
        post = _packet(4, 25, 133, 4)
        self.assertEqual(self.call(4, 50, "post", post), _OK)
        self.db.execute(
            sa.update(DwcGtsPending)
            .values({"created_at": 0})
            .where(DwcGtsPending.pid == sa.literal(50))
            .execution_options(synchronize_session=False)
        )
        self.assertEqual(self.call(4, 50, "post_finish", bytes(8)), _REFUSED)
        for mode in ("return", "result"):
            self.call(4, 50, "post", post)
            self.call(4, 50, "post_finish", bytes(8))
            runtime_options["UNISPY_PKMN_GTS_FLED_AFTER_SECS"] = "0"
            self.assertEqual(
                self.call(4, 50, mode), _OK if mode == "return" else b"\x03\x00"
            )
            self.assertEqual(self.call(4, 50, "get"), b"\x05\x00")

    def test_battle_layout_leaders_and_opponents(self):
        for gen, size, upload_len in [(4, 228, 239), (5, 240, 388)]:
            upload = "battletower/upload"
            download = "battletower/download"
            room = b"\x02\x08"
            self.assertEqual(self.call(gen, 44, "battletower/roomnum"), b"\x32\x00")
            self.assertEqual(
                self.call(gen, 44, download, room), bytes(7 * size + 30 * 34)
            )
            self.call(gen, 44, download, b"\x0a\x00", 400)
            self.call(gen, 44, upload, bytes(upload_len - 1), 400)
            for pid, wins in ((10, 7), (11, 6), (12, 7), (13, 0), (12, 1)):
                packet = (bytes([pid]) * size + room + bytes([wins])).ljust(
                    upload_len, b"\x00"
                )
                self.assertEqual(self.call(gen, pid, upload, packet), _OK)
            result = self.call(gen, 12, download, room)
            self.assertEqual(
                result[: 7 * size : size], bytes([11, 10, 11, 10, 11, 11, 10])
            )
            self.assertEqual(
                result[7 * size :], bytes([12]) * 34 + bytes([10]) * 34 + bytes(28 * 34)
            )
            with patch.object(battle, "_ROOM_LIMIT", 3):
                self.call(
                    gen,
                    44,
                    upload,
                    (bytes(size) + room + b"\x07").ljust(upload_len, b"\x00"),
                    503,
                )
            self.db.execute(text("SET CONSTRAINTS ALL IMMEDIATE"))
            self.db.execute(text("SET CONSTRAINTS ALL DEFERRED"))

    def test_capacity_replacement_and_expired_reclamation(self):
        info = _PREFIX[5] + "worldexchange/info.asp"
        with patch.object(tokens, "_MAX_TOKENS", 1):
            self.signed(5, 7, info, b"")
            q = self.signed(5, 7, info, b"")
            self.assertEqual(self.request(info, "pid=8").status, 503)
            self.assertEqual(self.request(info, q).body, _OK)
            self.signed(5, 7, info, b"")
            self.db.execute(
                sa.update(DwcPkmnWrapperTokens)
                .values({"expires_at": 0})
                .where(DwcPkmnWrapperTokens.pid == sa.literal(7))
                .execution_options(synchronize_session=False)
            )
            self.signed(5, 8, info, b"")

    def test_order_limit_and_generation_isolation(self):
        for pid in range(1, 10):
            self.call(4, pid, "post", _packet(4, 25, 133, pid))
            self.call(4, pid, "post_finish", bytes(8))
        order = self.call(4, 100, "search", _SEARCH)
        self.assertEqual(order[::292], bytes(range(9, 2, -1)))
        self.assertEqual(self.call(4, 100, "search", _SEARCH[:6] + b"\x00"), b"")
        self.assertEqual(
            self.call(4, 100, "search", _SEARCH[:2] + b"\x02" + _SEARCH[3:]), b""
        )
        self.assertEqual(
            self.call(4, 100, "search", _SEARCH[:3] + b"\x20" + _SEARCH[4:]), b""
        )
        self.assertEqual(self.call(5, 100, "search", _SEARCH), _OK)

    def test_expired_lock_can_be_reassigned_without_double_trade(self):
        self.call(4, 1, "post", _packet(4, 25, 133, 8))
        self.call(4, 1, "post_finish", bytes(8))
        for pid in (2, 3):
            listing = self.call(4, pid, "search", _SEARCH)
            self.assertEqual(
                self.call(4, pid, "exchange", _packet(4, 133, 25, pid, 1)), listing
            )
            self.db.execute(
                sa.update(DwcGtsRecords)
                .values({"locked_until": 0})
                .where(DwcGtsRecords.pid == sa.literal(1))
                .execution_options(synchronize_session=False)
            )
        self.assertEqual(self.call(4, 2, "exchange_finish", bytes(8)), _REFUSED)
        self.assertEqual(self.call(4, 3, "exchange_finish", bytes(8)), _OK)
        self.assertEqual(self.call(4, 1, "result")[0], 3)

    def test_simultaneous_competitors_and_duplicate_confirmations(self):
        owner = 1_000_000 + secrets.randbelow(900_000)
        buyers = [owner + 1, owner + 2, owner + 3]
        path = _PREFIX[4] + "worldexchange/exchange.asp"

        def clean():
            self.db.rollback()
            with Session(get_engine()) as db, db.begin():
                for model in (
                    DwcPkmnWrapperTokens,
                    DwcGtsRecords,
                    DwcGtsHistory,
                    DwcGtsProfiles,
                    DwcGtsPending,
                ):
                    db.execute(
                        sa.delete(model).where(model.pid.between(owner, buyers[-1]))
                    )

        self.addCleanup(clean)

        def simultaneous(url: str, queries: list[str]) -> list[bytes]:
            gate = Barrier(len(queries), timeout=10)

            def submit(q: str) -> bytes:
                with Session(get_engine()) as db, db.begin():
                    gate.wait()
                    return run_gts(db, Request(method="GET", path=url, query=q)).body

            with ThreadPoolExecutor(max_workers=len(queries)) as pool:
                return list(pool.map(submit, queries))

        self.call(4, owner, "post", _packet(4, 25, 133, 7))
        self.call(4, owner, "post_finish", bytes(8))
        listing = self.call(4, owner, "get")
        for pid in buyers:
            self.call(4, pid, "search", _SEARCH)
        requests = [
            self.signed(4, pid, path, _packet(4, 133, 25, 8, owner)) for pid in buyers
        ]
        self.db.commit()
        offers = simultaneous(path, requests)
        self.assertCountEqual(offers, [listing, _REFUSED, _REFUSED])
        winner = buyers[offers.index(listing)]
        path = _PREFIX[4] + "worldexchange/exchange_finish.asp"
        query = self.signed(4, winner, path, bytes(8))
        self.db.commit()
        replies = simultaneous(path, [query, query])
        self.assertCountEqual(replies, [_OK, b"error: token not found"])
        self.assertEqual(self.call(4, owner, "result")[0], 8)

    def test_finalization_conflict_and_savepoint_rollback_preserve_pending(self):
        self.call(4, 77, "post", _packet(4, 25, 133, 9))
        self.db.execute(
            pg.insert(DwcGtsRecords)
            .from_select(
                ["generation", "pid", "body", "deposited_at"],
                sa.select(
                    DwcGtsPending.generation,
                    DwcGtsPending.pid,
                    DwcGtsPending.body,
                    DwcGtsPending.created_at,
                )
                .select_from(DwcGtsPending)
                .where(DwcGtsPending.pid == sa.literal(77)),
                include_defaults=False,
            )
            .execution_options(dml_strategy="orm")
        )
        for _ in range(2):
            self.assertEqual(self.call(4, 77, "post_finish", bytes(8)), b"\x05\x00")
        self.assertEqual(self.call(4, 77, "return"), _OK)
        self.assertEqual(self.call(4, 77, "post_finish", bytes(8)), _OK)
        original = self.call(4, 78, "search", _SEARCH)
        self.call(4, 78, "exchange", _packet(4, 133, 25, 10, 77))
        with self.assertRaisesRegex(RuntimeError, "rollback"), self.db.begin_nested():
            self.assertEqual(self.call(4, 78, "exchange_finish", bytes(8)), _OK)
            raise RuntimeError("rollback")
        self.assertEqual(self.call(4, 77, "get"), original)
        self.assertEqual(
            self.db.scalar(
                sa.select(sa.func.count())
                .select_from(DwcGtsHistory)
                .where(DwcGtsHistory.pid == sa.literal(77))
            ),
            0,
        )
        self.assertEqual(self.call(4, 78, "exchange_finish", bytes(8)), _OK)
        self.assertEqual(self.call(4, 77, "result")[0], 10)
