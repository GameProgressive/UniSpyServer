"""Pokémon GTS routes, policy and generation-specific GameStats dispatch."""

from core.settings import runtime_options
import time

from sqlalchemy.orm import Session

import core.contracts.nintendo_wifi_connection.pokemon_global_trade_station_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from backends.protocols.nintendo_wifi_connection.pokemon import plain, resolve
from core.contracts.nintendo_wifi_connection.http import NintendoHttpPayload

from . import battle, world
from . import data as storage
from core.contracts.nintendo_wifi_connection.pokemon_global_trade_station_results import (
    PokemonGTSResult,
)
from .requests import PokemonGTSRequest
from .responses import PokemonGTSResponse

_PREFIXES = {4: "/pokemondpds", 5: "/syachi2ds/web"}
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
_ROUTES = {
    f"{prefix}/{family}/{action}.asp": (generation, family, action)
    for generation, prefix in _PREFIXES.items()
    for family, actions in _ACTIONS.items()
    for action in actions
}
_INFO_MODE = {
    "available": 1,
    "normal": 1,
    "online": 1,
    "maintenance": 6,
    "crowded": 7,
    "busy": 7,
}
_ERRORS = {
    "generic-error",
    "generic_error",
    "comms-error",
    "communications-error",
    "14",
}


def matches(path: str) -> bool:
    return path in _ROUTES


def _profile(
    db: Session,
    generation: int,
    pid: int,
    body: bytes | None,
    now: int,
    special_profile: bool,
) -> bytes | NintendoHttpPayload:
    if body is None:
        mode = _INFO_MODE.get(
            runtime_options.get("UNISPY_PKMN_GTS_INFO_MODE", "available")
            .strip()
            .lower()
        )
        if mode is None:
            return plain("invalid info mode", 503)
        if mode != 1:
            return mode
    elif len(body) != 100:
        return plain("invalid setProfile body", 400)
    storage.insert_gts_profiles(
        db, {"g": generation, "pid": pid, "body": body, "now": now}
    )
    if body is None:
        return 1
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
            self._result = PokemonGTSResult(
                body=b"ok", headers={"Content-Type": "text/plain; charset=utf-8"}
            )
            return
        self._result = PokemonGTSResult.model_validate(
            self._process(self._session, self._request.data), from_attributes=True
        )

    def _process(
        self, db: Session, request: fnt.PokemonGTSRequest
    ) -> NintendoHttpPayload:
        if request.path == "/" and request.method in {"GET", "HEAD"}:
            return plain("ok")
        route = _ROUTES.get(request.path)
        if route is None:
            return plain("unknown pokemon route", 404)
        generation, family, action = route
        try:
            ttl = int(
                runtime_options.get("UNISPY_PKMN_GTS_WRAPPER_TOKEN_TTL_SECS", "300")
            )
            age = runtime_options.get("UNISPY_PKMN_GTS_FLED_AFTER_SECS")
            fled_after = int(age) if age is not None else None
        except ValueError:
            return plain("invalid GTS lifetime", 503)
        if ttl <= 0 or (fled_after is not None and fled_after < 0):
            return plain("invalid GTS lifetime", 503)
        resolved = resolve(db, request, ttl)
        if isinstance(resolved, NintendoHttpPayload):
            return resolved
        pid, body = resolved
        now = int(time.time())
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
                result = 14
            elif action == "result" and mode not in {"normal", "default"}:
                return plain("invalid result mode", 503)
            else:
                result = world.handle(
                    db, generation, pid, action, request, now, fled_after
                )
        if isinstance(result, int):
            result = PokemonGTSResult(outcome=result)
        if isinstance(result, PokemonGTSResult):
            result.headers["Content-Type"] = "application/octet-stream"
        if isinstance(result, NintendoHttpPayload):
            return result
        return NintendoHttpPayload(
            body=result, headers={"Content-Type": "application/octet-stream"}
        )
