"""Synthetic Pokémon service packets. The database transaction rolls back per test."""

import json
import struct
import unittest
from unittest.mock import patch
from urllib.parse import urlencode

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg
from sqlalchemy.orm import Session

from backends.library.database.engine import get_engine
from backends.library.database.protocols.nintendo_wifi_connection import (
    DwcPkmnGamesyncPlayers,
    DwcPkmnGamesyncSessions,
    DwcPkmnPlazaSubmissions,
    DwcPkmnTerminalVideos,
    DwcPkmnTrainerPeriods,
    DwcPkmnTrainerScores,
)
from backends.protocols.nintendo_wifi_connection import (
    pokemon_game_sync as gamesync,
)
from backends.protocols.nintendo_wifi_connection.pokemon_game_sync.handlers import (
    PokemonGameSyncHandler,
)
from backends.protocols.nintendo_wifi_connection.pokemon_game_sync.requests import (
    PokemonGameSyncRequest,
)
from backends.protocols.nintendo_wifi_connection.pokemon_global_terminal.handlers import (
    PokemonGlobalTerminalHandler,
)
from backends.protocols.nintendo_wifi_connection.pokemon_global_terminal.requests import (
    PokemonGlobalTerminalRequest,
)
from backends.protocols.nintendo_wifi_connection.pokemon_plaza.handlers import (
    PokemonPlazaHandler,
)
from backends.protocols.nintendo_wifi_connection.pokemon_plaza.requests import (
    PokemonPlazaRequest,
)
from backends.protocols.nintendo_wifi_connection.pokemon_validation.handlers import (
    PokemonValidationHandler,
)
from backends.protocols.nintendo_wifi_connection.pokemon_validation.requests import (
    PokemonValidationRequest,
)
from core.contracts.nintendo_wifi_connection.http import Request, Response
from core.settings import runtime_options
from frontends.nintendo_wifi_connection.library import pokemon
from frontends.nintendo_wifi_connection.protocols.pokemon_game_sync.contracts import (
    wire as sync_wire,
)
from frontends.nintendo_wifi_connection.protocols.pokemon_global_terminal.contracts.encoding import (
    _video_serial,
)
from frontends.nintendo_wifi_connection.protocols.pokemon_global_terminal.contracts.terminal import (
    crypt_gen4,
)
from frontends.nintendo_wifi_connection.protocols.pokemon_validation.contracts import (
    validation as vldt,
)
from tests.integration.support.protocol_helpers import in_session

run_plaza = in_session(PokemonPlazaHandler, PokemonPlazaRequest)
run_vldt = in_session(PokemonValidationHandler, PokemonValidationRequest)
run_gamesync = in_session(PokemonGameSyncHandler, PokemonGameSyncRequest)
run_terminal = in_session(PokemonGlobalTerminalHandler, PokemonGlobalTerminalRequest)


def _record(move: int = 1) -> bytes:
    # Independent Gen V sample, personality permutation 6 (B,A,C,D).
    growth = bytearray(32)
    growth[0], growth[13] = 25, 65
    moves = struct.pack("<H30x", move)
    words = struct.unpack("<64H", moves + growth + bytes(64))
    checksum = state = sum(words) & 65535
    data = bytearray(struct.pack("<I2xH", 6 << 13, checksum))
    for word in words:
        state = (1103515245 * state + 24691) & 0xFFFFFFFF
        data.extend(struct.pack("<H", word ^ (state >> 16)))
    return bytes(data) + bytes(84)


class WireTests(unittest.TestCase):
    def test_validate_party_checksum_and_moves(self):
        self.assertTrue(vldt.valid_record(pokemon.parse_record(_record())))
        self.assertFalse(vldt.valid_record(pokemon.parse_record(_record(165))))
        self.assertFalse(vldt.valid_record(pokemon.parse_record(_record(560))))
        damaged = bytearray(_record())
        damaged[55] ^= 1
        self.assertFalse(vldt.valid_record(pokemon.parse_record(bytes(damaged))))
        tail = b"\xee" * 128
        with (
            patch.dict(runtime_options, UNISPY_PKMN_VLDT_RESPONSE_TAIL_HEX=tail.hex()),
            Session() as db,
        ):
            for mode in (0, 0x100):
                request = Request(
                    method="POST",
                    path="/pokemon/validate",
                    body=b"test\0" + struct.pack("<H", mode) + _record() + _record(165),
                )
                self.assertEqual(
                    run_vldt(db, request).body, b"\1" + bytes(7) + b"\x3c" + tail
                )
            with patch.dict(runtime_options, UNISPY_PKMN_VLDT_SIGNATURE_HEX="00" * 128):
                self.assertEqual(
                    run_vldt(
                        db,
                        Request(method="POST", path="/pokemon/validate", body=bytes(3)),
                    ).status,
                    503,
                )

    def test_validate_rejects_unsupported_and_truncated(self):
        with Session() as db:
            for body in (
                b"abc",
                b"\xff\0\0\0",
                b"abc\0\0",
                b"abc\0\0\4",
                b"abc\0\0\1a",
            ):
                self.assertEqual(
                    run_vldt(
                        db, Request(method="POST", path="/pokemon/validate", body=body)
                    ).status,
                    400,
                )

    def test_game_sync_ids(self):
        for pid, gsid in (
            (1231499195, "57MQYEFXLE"),
            (45991782, "G5T5MB69TA"),
            (381955984, "S6MJNM63AC"),
            (1640375006, "8YJN6SKKGF"),
        ):
            self.assertEqual(sync_wire.game_sync_id(pid), gsid)
            self.assertTrue(sync_wire.valid_id(gsid))
        for invalid in ("57MQYEFXL9", "AAAAAAAAAA", "G5T5MB69T", "0000000000"):
            self.assertFalse(sync_wire.valid_id(invalid))

    def test_terminal_rejects_truncated_packets(self):
        with Session() as db:
            for gen, opcode, size in [
                (4, 0x08, 0x360),
                (5, 0x08, 0x370),
                (4, 0xDA, 0x14C),
                (5, 0xF0, 0x1AE8),
            ]:
                for n in (size - 1, size + 1):
                    packet = struct.pack("<IB", n, opcode).ljust(n, b"\0")
                    self.assertEqual(
                        run_terminal(
                            db, Request(method="TCP", path=f"/gen{gen}", body=packet)
                        ).status,
                        400,
                    )
            data = bytearray(0x1AE8)
            struct.pack_into("<IB", data, 0, len(data), 0xF0)
            struct.pack_into("<I", data, 0x19E4, 257)
            self.assertEqual(
                run_terminal(
                    db, Request(method="TCP", path="/gen5", body=bytes(data))
                ).status,
                400,
            )

    def test_terminal_known_packets(self):
        self.assertEqual(crypt_gen4(bytes(8)), bytes(5) + b"\x5c\x3d\x0e")
        self.assertEqual(_video_serial(1), 807262491441)
        self.assertEqual(_video_serial(10), 604723863350)


@unittest.skipUnless(
    runtime_options.get("UNISPY_TEST_POSTGRES") == "1", "disposable PostgreSQL"
)
class PokemonTests(unittest.TestCase):
    def setUp(self):
        self.db = self.enterContext(Session(get_engine()))
        self.enterContext(
            patch.dict(
                runtime_options,
                UNISPY_PKMN_PLAZA_KEY="unit-test-title",
                UNISPY_PKMN_PLAZA_INTERNAL_TOKEN="unit-test-publisher",
                UNISPY_PKMN_GAMESYNC_BASIC_AUTH_HEADER="Basic dGVzdA==",
            )
        )

    def sync(
        self,
        op: str,
        token: str,
        body: bytes | None = None,
        gsid: str = "57MQYEFXLE",
        rom: int = 21,
    ) -> Response:
        query = urlencode(
            {"p": op, "tok": token, "gsid": gsid, "rom": rom, "langcode": 2}
        )
        return run_gamesync(
            self.db,
            Request(
                method="GET" if body is None else "POST",
                path="/dsio/gw",
                headers={"authorization": "Basic dGVzdA=="},
                query=query,
                body=body or b"",
            ),
        )

    def test_game_sync_cycle(self):
        owner = gamesync.issue_session(self.db, "player", sync_wire.session_token())
        self.assertEqual(
            self.sync("account.createdata", owner, b"1231499195\0").body, bytes(128)
        )
        self.assertEqual(
            self.sync("account.createdata", owner, b"1231499195").body[0], 2
        )
        self.assertEqual(self.sync("account.playstatus", owner).body, bytes(130))
        self.assertEqual(self.sync("savedata.getbw", owner).body[0], 5)
        self.assertEqual(
            self.sync("savedata.upload", owner, b"binary\0save").body, bytes(128)
        )
        self.assertEqual(self.sync("savedata.upload", owner, b"overwrite").body[0], 1)
        self.assertEqual(
            self.sync("savedata.getbw", owner).body, bytes(128) + b"binary\0save"
        )
        self.assertEqual(self.sync("account.playstatus", owner).body[128:], b"\1\0")
        self.db.execute(
            sa.update(DwcPkmnGamesyncPlayers)
            .values({"download_payload": sa.bindparam("p_payload")})
            .where(DwcPkmnGamesyncPlayers.gsid == sa.literal("57MQYEFXLE"))
            .execution_options(synchronize_session=False),
            {"p_payload": b"dream"},
        )
        self.assertEqual(
            self.sync("savedata.download", owner).body, bytes(128) + b"dream"
        )
        self.assertEqual(
            self.sync("savedata.download.finish", owner, b"").body, bytes(128)
        )
        self.assertEqual(self.sync("savedata.download", owner).body, bytes(128))
        self.assertEqual(self.sync("savedata.upload", owner, b"new", rom=22).body[0], 1)
        self.assertEqual(self.sync("savedata.upload", owner, b"new").body[0], 0)
        with patch.dict(
            runtime_options, UNISPY_PKMN_GAMESYNC_SLEEPY_BITLIST_HEX="ff" * 128
        ):
            self.assertEqual(
                self.sync("sleepily.bitlist", owner).body, bytes(128) + b"\xff" * 128
            )
        self.assertEqual(self.sync("worldbattle.download", owner).status, 502)

    def test_game_sync_ownership_and_expiry(self):
        owner, other = (
            gamesync.issue_session(self.db, "one", sync_wire.session_token()),
            gamesync.issue_session(self.db, "two", sync_wire.session_token()),
        )
        self.assertEqual(
            self.sync("account.create.upload", owner, b"data", rom=22).body, bytes(128)
        )
        self.assertEqual(self.sync("savedata.getbw", owner).body[0], 10)
        self.assertEqual(self.sync("savedata.getbw", other).body[0], 8)
        self.assertEqual(self.sync("savedata.download.finish", other, b"").body[0], 1)
        self.assertEqual(self.sync("savedata.upload", other, b"data").body[0], 1)
        self.assertEqual(
            self.sync("account.playstatus", owner, gsid="AAAAAAAAAA").body[0], 8
        )
        self.assertEqual(self.sync("account.playstatus", "bogus").status, 401)
        self.db.execute(
            sa.update(DwcPkmnGamesyncSessions)
            .values({"expires_at": sa.func.now()})
            .where(DwcPkmnGamesyncSessions.owner_id == sa.literal("one"))
            .execution_options(synchronize_session=False)
        )
        self.assertEqual(self.sync("account.playstatus", owner).status, 401)

    def plaza_request(self, route: str, body: bytes = b"") -> Response:
        path = f"/pokemondpds/web/enc/lobby/{route}.asp"
        token = run_plaza(
            self.db, Request(method="GET", path=path, query="pid=95")
        ).body
        self.assertEqual(len(token), 32)
        query = urlencode(
            {
                "pid": 95,
                "hash": pokemon.sign_token("unit-test-title", token.decode()),
                "data": pokemon.encode_payload(95, body),
            }
        )
        req = Request(method="GET", path=path, query=query)
        response = run_plaza(self.db, req)
        self.assertIn(b"token not found", run_plaza(self.db, req).body)
        return response

    def test_plaza_profile_answer_and_replay(self):
        data = bytes(range(168))
        self.assertEqual(self.plaza_request("checkProfile", data).body, data[16:])
        self.assertEqual(self.plaza_request("checkProfile", data[:-1]).status, 400)
        info = struct.pack("<i16siiiIiHH", 95, b"example", 4, 5, 1, 42, 0, 13, 5)
        self.assertEqual(
            self.plaza_request("submitQuestionnaire", info).body, b"\0\0\0\0thx\0"
        )
        self.assertEqual(
            self.plaza_request("submitQuestionnaire", bytes(44)).status, 400
        )
        row = self.db.execute(
            sa.select(
                DwcPkmnPlazaSubmissions.serial,
                DwcPkmnPlazaSubmissions.question,
                DwcPkmnPlazaSubmissions.answer,
                DwcPkmnPlazaSubmissions.ot,
            )
            .select_from(DwcPkmnPlazaSubmissions)
            .where(DwcPkmnPlazaSubmissions.pid == sa.literal(95))
        ).one()
        self.assertEqual(tuple(row), (4, 5, 1, 42))

    def test_plaza_atomic_runtime_publication(self):
        def publish(fields, token="unit-test-publisher"):
            return run_plaza(
                self.db,
                Request(
                    path="/internal/pkmn-plaza/runtime-state",
                    method="POST",
                    headers={
                        "authorization": "Bearer " + token,
                        "content-type": "application/json",
                    },
                    body=json.dumps(fields).encode(),
                ),
            ).status

        self.assertEqual(self.plaza_request("getSchedule").status, 503)
        self.assertEqual(publish({"vip_records": []}, "bad"), 401)
        self.assertEqual(publish({"vip_records": []}), 409)
        question = {
            "question_serial_no": 1,
            "question_no": 2,
            "question_sentence": "Yes?",
            "answers": ["Yes", "No", "N/A"],
            "multi_language_summarize_flags": [0] * 12,
            "is_special_week": False,
        }
        schedule = {
            "lock_time": 12,
            "random": 1,
            "room_flag": 0,
            "room_type": 3,
            "season": 1,
            "schedule_records": [{"time": 7, "event": "Parade"}],
        }
        state = {
            "vip_records": [{"profile_id": 42, "key": 12}],
            "schedule": schedule,
            "questionnaire": {
                "current_questionnaire_record": question,
                "last_questionnaire_record": question,
                "last_result": [1, 2, 3],
                "last_multi_result": [4, 5, 6],
            },
        }
        self.assertEqual(publish(state), 204)
        self.assertEqual(
            self.plaza_request("getSchedule").body,
            struct.pack("<4xIIIBBHii", 12, 1, 0, 3, 1, 1, 7, 18),
        )
        self.assertEqual(
            self.plaza_request("getVIP").body, struct.pack("<4xii", 42, 12)
        )
        survey = self.plaza_request("getQuestionnaire").body
        self.assertEqual(len(survey), 732)
        self.assertEqual(survey[-24:], struct.pack("<6i", 1, 2, 3, 4, 5, 6))
        self.assertEqual(
            publish({"schedule": {**schedule, "room_type": 300}, "vip_records": []}),
            400,
        )
        self.assertEqual(
            self.plaza_request("getVIP").body, struct.pack("<4xii", 42, 12)
        )
        self.assertEqual(publish({"vip_records": []}), 204)
        self.assertEqual(self.plaza_request("getVIP").body, bytes(4))
        self.assertEqual(self.plaza_request("getQuestionnaire").body, survey)

    def send_frame(self, gen: int, op: int, data: bytes, pid: int = 77) -> bytes:
        frame = (
            struct.pack("<IBB2xI", 320 + len(data), op, 0x54, pid).ljust(320, b"\0")
            + data
        )
        if gen == 4:
            frame = crypt_gen4(frame)
        response = run_terminal(
            self.db, Request(method="TCP", path=f"/gen{gen}", body=frame)
        )
        self.assertEqual(response.status, 200)
        result = crypt_gen4(response.body) if gen == 4 else response.body
        self.assertEqual(result[:6], struct.pack("<IBB", len(result), op, 0x54))
        return result[6:]

    def test_terminal_galleries(self):
        for gen, op, size, pos, limit in (
            (4, 8, 0x220, 0, 20),
            (4, 0x20, 0xE0, 0x8C, 10),
            (5, 8, 0x230, 0x84, 5),
        ):
            rows = []
            for pid in range(limit + 2):
                data = bytearray(size)
                struct.pack_into("<H", data, pos, 25)
                serial = self.send_frame(gen, op, bytes(data), pid)
                self.assertEqual(len(serial), 10)
                self.assertEqual(serial[:2], bytes(2))
                payload = (
                    struct.pack("<II", pid, 25) + serial[2:] + data[4:]
                    if gen == 4 and op == 8
                    else struct.pack("<I", pid) + serial[2:] + data
                )
                rows.insert(0, payload)
            self.assertEqual(
                self.send_frame(gen, op + 1, struct.pack("<4xI4x", 25)),
                struct.pack("<2xI", limit) + b"".join(rows[:limit]),
            )
            self.assertEqual(self.send_frame(gen, op + 1, bytes(12)), bytes(6))

    def test_terminal_video_roundtrip(self):
        for gen, op, size, header_len, category in (
            (4, 0xD8, 7500, 228, 0x02),
            (5, 0xF0, 6308, 196, 0x68),
        ):
            video = bytearray(size)
            video[0x17:0x19] = b"\x07\x0c"
            video[0xA6] = category
            struct.pack_into("<H", video, 0x80, 25)
            extra = b"" if gen == 4 else struct.pack("<I256s", 3, b"sig")
            serial = self.send_frame(gen, op, bytes(video) + extra)[2:]
            self.assertEqual(len(serial), 8)
            search = bytearray(28)
            struct.pack_into("<IHB", search, 0, 0, 25, 0xFB if gen == 4 else 0x28)
            if gen == 4:
                search[7:9] = b"\x07\x0c"
            else:
                search[8] = 1
                search[10:12] = b"\x07\x0c"
            expected = struct.pack("<2xII", 1, 77) + serial + video[:header_len]
            self.assertEqual(self.send_frame(gen, op + 1, bytes(search)), expected)
            search[4] = 26
            self.assertEqual(self.send_frame(gen, op + 1, bytes(search)), bytes(6))
            search[0] = 1 if gen == 4 else 3
            self.assertEqual(self.send_frame(gen, op + 1, bytes(search)), expected)
            self.assertEqual(
                self.send_frame(gen, op + 2, serial + bytes(4)),
                struct.pack("<2xI", 77) + serial + video,
            )
            self.assertEqual(self.send_frame(gen, op + 3, serial), bytes(2))
            self.assertEqual(self.send_frame(gen, op + 3, bytes(8)), b"\2\0")
        self.assertEqual(self.send_frame(4, 0xDB, serial), b"\2\0")
        self.assertEqual(
            self.db.scalar(
                sa.select(sa.func.count())
                .select_from(DwcPkmnTerminalVideos)
                .where(
                    sa.and_(
                        (DwcPkmnTerminalVideos.views == sa.literal(1)),
                        (DwcPkmnTerminalVideos.saves == sa.literal(1)),
                    )
                )
            ),
            2,
        )

    def test_terminal_trainer_rankings(self):
        self.assertEqual(self.send_frame(4, 0xF0, b""), b"\2\0")
        self.db.execute(
            pg.insert(DwcPkmnTrainerPeriods)
            .values(
                [
                    {
                        "starts_at": (
                            sa.func.now() - sa.cast(sa.literal("2 weeks"), pg.INTERVAL)
                        ),
                        "ends_at": (
                            sa.func.now() - sa.cast(sa.literal("1 week"), pg.INTERVAL)
                        ),
                        "record_types": pg.array(
                            [sa.literal(1), sa.literal(2), sa.literal(3)]
                        ),
                    },
                    {
                        "starts_at": (
                            sa.func.now() - sa.cast(sa.literal("1 week"), pg.INTERVAL)
                        ),
                        "ends_at": (
                            sa.func.now() + sa.cast(sa.literal("1 week"), pg.INTERVAL)
                        ),
                        "record_types": pg.array(
                            [sa.literal(4), sa.literal(5), sa.literal(6)]
                        ),
                    },
                ]
            )
            .execution_options(dml_strategy="orm")
        )
        self.assertEqual(self.send_frame(4, 0xF0, b""), b"\0\0\4\5\6\x1c")
        self.assertEqual(self.send_frame(4, 0xF1, bytes(36)), b"\2\0")
        for value in (150, 70):
            data = struct.pack("<2xBBH6x6I", 7, 9, 25, 4, value, 5, value, 6, value)
            result = self.send_frame(4, 0xF1, data)
            self.assertEqual(len(result), 1586)
            self.assertEqual(result[2:6], struct.pack("<I", 1))
            self.assertEqual(result[1370:1375], struct.pack("<IB", 4, 9))
            self.assertEqual(result[1375 + 15], 7)
            self.assertEqual(
                result[1375 + 15 + 12 : 1375 + 15 + 14], struct.pack("<H", 25)
            )
            self.assertEqual(
                self.db.scalar(
                    sa.select(sa.func.sum(DwcPkmnTrainerScores.score))
                    .select_from(DwcPkmnTrainerScores)
                    .where(DwcPkmnTrainerScores.pid == sa.literal(77))
                ),
                value * 3,
            )
