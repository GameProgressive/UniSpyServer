"""Pokémon Global Terminal. The generation is selected by the TCP listener."""

from collections import defaultdict

from sqlalchemy.orm import Session

import core.contracts.nintendo_wifi_connection.pokemon_global_terminal_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from core.contracts.nintendo_wifi_connection.pokemon import Terminal
from core.contracts.nintendo_wifi_connection.pokemon_global_terminal_results import (
    PokemonGlobalTerminalResult,
)

from . import data as storage
from .requests import PokemonGlobalTerminalRequest
from .responses import PokemonGlobalTerminalResponse


def _gallery(db: Session, pid: int, data: Terminal) -> dict:
    kind = data.gallery
    if data.action == "publish":
        category = data.category
        serial = storage.insert_pkmn_terminal_gallery(
            db, {"kind": kind, "pid": pid, "category": category, "data": data.content}
        )
        return dict(serial=serial)
    category = data.category
    rows = storage.select_pkmn_terminal_gallery(
        db,
        {
            "kind": kind,
            "category": category,
            "limit": {"musical": 5, "dressup": 10, "box": 20}[kind],
        },
    ).all()
    return dict(
        items=[
            (row.pid, category if kind == "box" else None, row.serial, bytes(row.data))
            for row in rows
        ]
    )


def _upload_video(db: Session, gen: int, pid: int, data: Terminal) -> dict | None:

    if data.sequence is None:
        return dict(sequence=storage.select_upload_video(db).scalar_one())
    key, serial = data.sequence, data.serial
    if not 1 <= key < 10**12 or not 10**11 <= serial < 10**12:
        return None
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
    return dict(serial=serial)


def _search_videos(db: Session, gen: int, data: Terminal) -> dict:
    species, country, region = data.species, data.country, data.region
    formats, popular = data.formats, data.popular
    # Decay while reading instead of refreshing the whole table as epochs roll over.
    rows = storage.select_pkmn_terminal_videos(
        db,
        {
            "gen": gen,
            "formats": formats,
            "ranked": data.ranked,
            "species": species,
            "country": country,
            "region": region,
            "popular": popular,
        },
    ).all()
    return dict(items=[(row.pid, None, row.serial, bytes(row.header)) for row in rows])


def _video_event(db: Session, gen: int, serial: int, saved: bool) -> dict:
    if serial > 999999999999:
        return dict(error=True)
    row = storage.update_pkmn_terminal_videos(
        db, {"serial": serial, "gen": gen, "view": int(not saved), "save": int(saved)}
    ).first()
    if row is None:
        return dict(error=True)
    if saved:
        return {}
    return dict(video=(row.pid, serial, bytes(row.header), bytes(row.data)))


def _rankings(db: Session, pid: int, data: Terminal) -> dict:
    if data.entries:
        storage.select_rankings(db)
    periods = storage.select_pkmn_trainer_periods(db).all()
    if len(periods) != 2 or not periods[0].active:
        return dict(error=True)
    current, previous = periods
    if not data.entries:
        return dict(types=current.record_types)
    month, trainer, species, entries = (
        data.month,
        data.trainer,
        data.species,
        data.entries,
    )
    if [kind for kind, _ in entries] != current.record_types:
        return dict(error=True)
    storage.delete_pkmn_trainer_scores(db, {"previous": previous.id})
    retained = storage.select_pkmn_trainer_scores_rankings(
        db, {"current": current.id, "pid": pid}
    ).scalar_one()
    if retained + len(entries) > 65536:
        return dict(error=True)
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
    return dict(
        groups=[
            (kind, not period.active, [groups[period.id, kind, i] for i in (1, 2, 3)])
            for period in (previous, current)
            for kind in period.record_types
        ]
    )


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
        gen, pid = request.generation, request.pid
        if request.action in ("publish", "browse"):
            body = _gallery(db, pid, request)
        elif request.action == "rankings":
            body = _rankings(db, pid, request)
        elif request.action == "upload":
            body = _upload_video(db, gen, pid, request)
            if body is None:
                return PokemonGlobalTerminalResult(status=400)
        elif request.action == "search":
            body = _search_videos(db, gen, request)
        else:
            serial = request.serial
            body = _video_event(db, gen, serial, request.action == "save")
        return PokemonGlobalTerminalResult(**body)
