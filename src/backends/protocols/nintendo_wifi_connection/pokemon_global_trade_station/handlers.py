"""Pokémon GTS routes, policy and generation-specific GameStats dispatch."""

import time

from sqlalchemy.orm import Session

import core.contracts.nintendo_wifi_connection.pokemon_global_trade_station_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from backends.protocols.nintendo_wifi_connection.pokemon import notice, resolve
from core.contracts.nintendo_wifi_connection.http import NintendoHttpPayload
from core.contracts.nintendo_wifi_connection.pokemon_global_trade_station_results import (
    PokemonGTSResult,
)
from core.settings import runtime_options

from . import battle, world
from . import data as storage
from .requests import PokemonGTSRequest
from .responses import PokemonGTSResponse

_ACTIONS = {
    "common": ("setProfile",),
    "worldexchange": (
        "info",
        "result",
        "get",
        "delete",
        "return",
        "post",
        "post_finish",
        "search",
        "exchange",
        "exchange_finish",
    ),
    "battletower": ("info", "roomnum", "download", "upload"),
}
_INFO_MODE = {
    "available": "ok",
    "normal": "ok",
    "online": "ok",
    "maintenance": "maintenance",
    "crowded": "crowded",
    "busy": "crowded",
}
_ERRORS = {
    "generic-error",
    "generic_error",
    "comms-error",
    "communications-error",
    "14",
}


def _profile(
    db: Session,
    generation: int,
    pid: int,
    body: bytes | None,
    now: int,
    special_profile: bool,
) -> str | bytes | NintendoHttpPayload:
    if body is None:
        mode = _INFO_MODE.get(
            runtime_options.get("UNISPY_PKMN_GTS_INFO_MODE", "available")
            .strip()
            .lower()
        )
        if mode is None:
            return notice("invalid_info_mode")
        if mode != "ok":
            return mode
    storage.insert_gts_profiles(
        db, {"g": generation, "pid": pid, "body": body, "now": now}
    )
    if body is None:
        return "ok"
    return PokemonGTSResult(profile_special=special_profile)


class PokemonGTSHandler(HandlerBase[PokemonGTSRequest]):
    _request: PokemonGTSRequest
    _result: PokemonGTSResult
    response: PokemonGTSResponse

    def _request_check(self) -> None:
        self._error = self._request.check()

    def _data_operate(self) -> None:
        if self._error:
            self._result = PokemonGTSResult(status=self._error)
            return
        if self._request.data.path == "/" and self._request.data.method in (
            "GET",
            "HEAD",
        ):
            self._result = PokemonGTSResult(notice="healthy")
            return
        self._result = PokemonGTSResult.model_validate(
            self._process(self._session, self._request.data), from_attributes=True
        )

    def _process(
        self, db: Session, request: fnt.PokemonGTSRequest
    ) -> NintendoHttpPayload:
        if request.path == "/" and request.method in {"GET", "HEAD"}:
            return notice("healthy")
        generation, family, action = request.generation, request.family, request.action
        if generation not in (4, 5) or action not in _ACTIONS.get(family, ()):
            return notice("unknown_pokemon_route")
        try:
            ttl = int(
                runtime_options.get("UNISPY_PKMN_GTS_WRAPPER_TOKEN_TTL_SECS", "300")
            )
            age = runtime_options.get("UNISPY_PKMN_GTS_FLED_AFTER_SECS")
            fled_after = int(age) if age is not None else None
        except ValueError:
            return notice("invalid_gts_lifetime")
        if ttl <= 0 or (fled_after is not None and fled_after < 0):
            return notice("invalid_gts_lifetime")
        resolved = resolve(db, request, ttl)
        if isinstance(resolved, NintendoHttpPayload):
            return resolved
        pid, body = resolved
        now = int(time.time())
        if action == "setProfile" and request.invalid_shape:
            return notice("invalid_setprofile_body")
        if action in {"setProfile", "info"}:
            result = _profile(
                db,
                generation,
                pid,
                body if action == "setProfile" else None,
                now,
                request.special_profile,
            )
        elif family == "battletower":
            result = battle.handle(db, generation, pid, action, request)
        else:
            mode = (
                runtime_options.get("UNISPY_PKMN_GTS_RESULT_MODE", "normal")
                .strip()
                .lower()
            )
            if action == "result" and mode in _ERRORS:
                result = "error"
            elif action == "result" and mode not in {"normal", "default"}:
                return notice("invalid_result_mode")
            else:
                result = world.handle(
                    db, generation, pid, action, request, now, fled_after
                )
        if isinstance(result, str):
            result = PokemonGTSResult(outcome=result, generation=generation)
        if isinstance(result, NintendoHttpPayload):
            return result
        return NintendoHttpPayload(body=result)
