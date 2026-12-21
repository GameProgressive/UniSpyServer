"""Generation IV Plaza lobby, profile exchange and operator-managed live events."""

from sqlalchemy.orm import Session

import core.contracts.nintendo_wifi_connection.pokemon_plaza_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from backends.protocols.nintendo_wifi_connection.admin import authorized
from backends.protocols.nintendo_wifi_connection.pokemon import plain, resolve
from core.contracts.nintendo_wifi_connection.http import NintendoHttpPayload
from core.contracts.nintendo_wifi_connection.pokemon_plaza_results import (
    PokemonPlazaResult,
)
from core.settings import runtime_options

from . import data as storage
from .requests import PokemonPlazaRequest
from .responses import PokemonPlazaResponse

_BASE = "/pokemondpds/web/enc/lobby/"
_STATE_PATH = "/internal/pkmn-plaza/runtime-state"
_GET = {
    "getSchedule.asp": "schedule",
    "getVIP.asp": "vip",
    "getQuestionnaire.asp": "questionnaire",
}


def _update(db: Session, request: fnt.PokemonPlazaRequest) -> NintendoHttpPayload:
    token = "UNISPY_PKMN_PLAZA_INTERNAL_TOKEN"
    if not runtime_options.get(token, "").strip():
        return NintendoHttpPayload(status=404)
    if not authorized(request, token):
        return NintendoHttpPayload(status=401)
    if request.method != "POST":
        return NintendoHttpPayload(status=405)
    if request.state is None:
        return NintendoHttpPayload(status=400)
    fields = request.state.model_dump()
    if all(value is None for value in fields.values()):
        return NintendoHttpPayload(status=400)
    if None in fields.values():
        # Patches can only apply to a fully provisioned state. COALESCE retains
        # values from the latest committed revision during concurrent updates.
        updated = storage.update_pkmn_plaza_runtime(db, fields)
        return NintendoHttpPayload(status=204 if updated else 409)
    storage.insert_pkmn_plaza_runtime(db, fields)
    return NintendoHttpPayload(status=204)


def _binary(body: bytes) -> NintendoHttpPayload:
    return NintendoHttpPayload(
        body=body, headers={"Content-Type": "application/octet-stream"}
    )


class PokemonPlazaHandler(HandlerBase[PokemonPlazaRequest]):
    _request: PokemonPlazaRequest
    _result: PokemonPlazaResult
    response: PokemonPlazaResponse

    def _request_check(self) -> None:
        self._error = self._request.check()

    def _data_operate(self) -> None:
        if self._error:
            self._result = PokemonPlazaResult(status=self._error)
            return
        if self._request.data.path == "/" and self._request.data.method in (
            "GET",
            "HEAD",
        ):
            self._result = PokemonPlazaResult(
                body=b"ok", headers={"Content-Type": "text/plain; charset=utf-8"}
            )
            return
        self._result = PokemonPlazaResult.model_validate(
            self._process(self._session, self._request.data), from_attributes=True
        )

    def _process(
        self, db: Session, request: fnt.PokemonPlazaRequest
    ) -> NintendoHttpPayload:
        if request.path == _STATE_PATH:
            return _update(db, request)
        route = request.path.removeprefix(_BASE)
        if not request.path.startswith(_BASE) or (
            route not in _GET
            and route not in ("checkProfile.asp", "submitQuestionnaire.asp")
        ):
            return plain("unknown pokemon plaza route", 404)
        if request.method not in ("GET", "POST"):
            return NintendoHttpPayload(status=405)
        try:
            ttl = int(
                runtime_options.get("UNISPY_PKMN_PLAZA_WRAPPER_TOKEN_TTL_SECS", "300")
            )
        except ValueError:
            return NintendoHttpPayload(status=503)
        result = resolve(db, request, ttl)
        if isinstance(result, NintendoHttpPayload):
            return result
        pid, body = result
        if route == "checkProfile.asp":
            if request.size != 168:
                return plain("invalid plaza profile request", 400)
            storage.insert_pkmn_plaza_profiles(db, {"pid": pid, "data": body})
            return _binary(request.echo)
        if route == "submitQuestionnaire.asp":
            if request.questionnaire is None:
                return plain("invalid plaza questionnaire submission", 400)
            values = request.questionnaire
            if values[0] != pid:
                return plain(
                    "questionnaire profile ID does not match authenticated PID", 400
                )
            columns = (
                "pid",
                "context",
                "serial",
                "question",
                "answer",
                "ot",
                "gender",
                "country",
                "region",
            )
            storage.insert_pkmn_plaza_submissions(
                db, dict(zip(columns, values, strict=True))
            )
            return PokemonPlazaResult(acknowledged=True)
        state = storage.select_pkmn_plaza_runtime(db).mappings().first()
        if state is None:
            return plain("pkmn-plaza runtime state is not provisioned", 503)
        return PokemonPlazaResult(state_data=bytes(state[_GET[route]]))
