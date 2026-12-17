"""Pokémon Global Terminal. The generation is selected by the TCP listener."""

import struct
from collections import defaultdict

from sqlalchemy.orm import Session

import core.contracts.nintendo_wifi_connection.pokemon_global_terminal_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from core.contracts.nintendo_wifi_connection.pokemon_global_terminal_results import (
    PokemonGlobalTerminalResult,
)
from core.contracts.nintendo_wifi_connection.pokemon import Terminal

from . import data as storage
from .requests import PokemonGlobalTerminalRequest
from .responses import PokemonGlobalTerminalResponse

_ERROR = b"\x02\0"
_OK = bytes(2)
_VIDEO_TEMPLATES = (
    "693612752240",
    "807262491441",
    "149738576472",
    "941763962753",
    "464299734614",
    "951097866355",
    "887444346296",
    "637756761957",
    "267232458978",
    "219179916569",
)


def _video_serial(key: int) -> int:
    # Public video numbers permute the decimal digits of a 12-place sequence.
    digits = list(map(int, f"{key:012d}"))
    template = list(map(int, _VIDEO_TEMPLATES[digits[-1]]))
    shift = (digits[9] + digits[10]) % 10
    if shift + template[1] > 9:
        template[0] -= 1
    template[0] = (template[0] + shift - digits[0]) % 9 or 9
    template[1] = (template[1] + shift) % 10
    for index in range(1, 10):
        template[index + 1] = (template[index + 1] + shift - digits[index]) % 10
    return int("".join(map(str, template)))


def _gallery(db: Session, gen: int, op: int, pid: int, data: Terminal) -> bytes:
    kind = "musical" if gen == 5 else "dressup" if op >= 0x20 else "box"
    if op in (0x08, 0x20):
        category = data.category
        serial = storage.insert_pkmn_terminal_gallery(
            db, {"kind": kind, "pid": pid, "category": category, "data": data.content}
        )
        return struct.pack("<2xQ", serial)
    category = data.category
    rows = storage.select_pkmn_terminal_gallery(
        db,
        {
            "kind": kind,
            "category": category,
            "limit": {"musical": 5, "dressup": 10, "box": 20}[kind],
        },
    ).all()
    result = bytearray(struct.pack("<2xI", len(rows)))
    for row in rows:
        if kind == "box":
            result.extend(struct.pack("<IIQ", row.pid, category, row.serial))
        else:
            result.extend(struct.pack("<IQ", row.pid, row.serial))
        result.extend(row.data)
    return bytes(result)


def _formats(gen: int, ranking: int, category: int) -> tuple[list[int], bool]:
    """Return matching metagames and whether to order by popularity."""
    if ranking:
        first = 1 if gen == 4 else 2
        cutoff = 15 if gen == 4 else 5
        if ranking == first:
            return list(range(cutoff)), True
        if ranking == first + 1:
            return list(range(cutoff, 256)), True
        return list(range(256)), False
    if gen == 4:
        spans = {
            0xFA: [0],
            0xFB: list(range(1, 7)),
            0xFC: [7],
            0xFD: list(range(8, 14)),
            0xFE: list(range(15)),
            0xFF: list(range(256)),
        }
        return spans.get(category, [category]), False
    if 0x28 <= category <= 0x2B:
        return [category, category + 0x40], False
    if category == 0x38:
        return list(range(0x38, 0x3C)), False
    return [category], False


def _upload_video(db: Session, gen: int, pid: int, data: Terminal) -> bytes | None:

    key = storage.select_upload_video(db).scalar_one()
    serial = _video_serial(key)
    storage.insert_pkmn_terminal_videos(
        db,
        {
            "key": key,
            "serial": serial,
            "gen": gen,
            "pid": pid,
            "header": data.header,
            "data": data.content,
            "signature": data.signature,
            "metagame": data.metagame,
            "country": data.country,
            "region": data.region,
            "party": data.party,
        },
    )
    return struct.pack("<2xQ", serial)


def _search_videos(db: Session, gen: int, data: Terminal) -> bytes:
    ranking, species, category, country, region = (
        data.ranking,
        data.species,
        data.category,
        data.country,
        data.region,
    )
    formats, popular = _formats(gen, ranking, category)
    # Decay while reading instead of refreshing the whole table as epochs roll over.
    rows = storage.select_pkmn_terminal_videos(
        db,
        {
            "gen": gen,
            "formats": formats,
            "ranked": ranking != 0,
            "species": species,
            "country": country,
            "region": region,
            "popular": popular,
        },
    ).all()
    return struct.pack("<2xI", len(rows)) + b"".join(
        struct.pack("<IQ", row.pid, row.serial) + bytes(row.header) for row in rows
    )


def _video_event(db: Session, gen: int, serial: int, saved: bool) -> bytes:
    if serial > 999999999999:
        return _ERROR
    row = storage.update_pkmn_terminal_videos(
        db, {"serial": serial, "gen": gen, "view": int(not saved), "save": int(saved)}
    ).first()
    if row is None:
        return _ERROR
    if saved:
        return _OK
    return struct.pack("<2xIQ", row.pid, serial) + bytes(row.header) + bytes(row.data)


def _encode_teams(
    scores: dict[int, int], count: int, start: int, code: str, show_scores: bool
) -> bytes:
    teams = sorted(scores, key=lambda t: (-scores[t], t))[:count]
    for team in range(start, start + count):
        if len(teams) == count:
            break
        if team not in scores:
            teams.append(team)
    result = struct.pack(f"<{count}{code}", *teams)
    if show_scores:
        result += struct.pack(f"<{count}Q", *(scores.get(team, 0) for team in teams))
    return result


def _rankings(db: Session, pid: int, data: Terminal) -> bytes:
    if data.entries:
        storage.select_rankings(db)
    periods = storage.select_pkmn_trainer_periods(db).all()
    if len(periods) != 2 or not periods[0].active:
        return _ERROR
    current, previous = periods
    if not data.entries:
        return _OK + bytes(current.record_types) + b"\x1c"
    month, trainer, species, entries = (
        data.month,
        data.trainer,
        data.species,
        data.entries,
    )
    if [kind for kind, _ in entries] != current.record_types:
        return _ERROR
    storage.delete_pkmn_trainer_scores(db, {"previous": previous.id})
    retained = storage.select_pkmn_trainer_scores_rankings(
        db, {"current": current.id, "pid": pid}
    ).scalar_one()
    if retained + len(entries) > 65536:
        return _ERROR
    storage.insert_pkmn_trainer_scores(
        db,
        [
            {
                "period": current.id,
                "pid": pid,
                "trainer": trainer,
                "month": month,
                "species": species,
                "kind": kind,
                "score": score,
            }
            for kind, score in entries
        ],
    )
    groups: dict[tuple[int, int, int], dict[int, int]] = defaultdict(dict)
    rows = storage.select_pkmn_trainer_scores(
        db, {"current": current.id, "previous": previous.id}
    )
    for row in rows:
        groups[row.period, row.record_type, row.dimension][row.id] = int(row.total)
    result = bytearray(_OK)
    for period in (previous, current):
        for kind in period.record_types:
            result.extend(struct.pack("<I", kind))
            for dimension, count, start, fmt in (
                (1, 16, 0, "B"),
                (2, 12, 1, "B"),
                (3, 20, 1, "H"),
            ):
                result.extend(
                    _encode_teams(
                        groups[period.id, kind, dimension],
                        count,
                        start,
                        fmt,
                        not period.active,
                    )
                )
    return bytes(result)


class PokemonGlobalTerminalHandler(HandlerBase[PokemonGlobalTerminalRequest]):
    _request: PokemonGlobalTerminalRequest
    _result: PokemonGlobalTerminalResult
    response: PokemonGlobalTerminalResponse

    def _request_check(self) -> None:
        self._error = self._request.check()

    def _data_operate(self) -> None:
        if self._error:
            self._result = PokemonGlobalTerminalResult(status=self._error)
            return
        self._result = self._process(self._session, self._request.data)

    def _process(
        self, db: Session, request: fnt.PokemonGlobalTerminalRequest
    ) -> PokemonGlobalTerminalResult:
        if request.method != "TCP" or request.path not in ("/gen4", "/gen5"):
            return PokemonGlobalTerminalResult(status=404)
        gen = 4 if request.path == "/gen4" else 5
        data = request.command
        op, pid = data.op, data.pid
        if op < 0xD8:
            body = _gallery(db, gen, op, pid, data)
        elif gen == 4 and op >= 0xF0:
            body = _rankings(db, pid, data)
        elif op in (0xD8, 0xF0):
            body = _upload_video(db, gen, pid, data)
            if body is None:
                return PokemonGlobalTerminalResult(status=400)
        elif op in (0xD9, 0xF1):
            body = _search_videos(db, gen, data)
        else:
            serial = data.serial
            body = _video_event(db, gen, serial, op in (0xDB, 0xF3))
        return PokemonGlobalTerminalResult(body=body)
