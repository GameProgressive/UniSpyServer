"""Gen V random matchup and GTS soft validation of encrypted party records."""

from sqlalchemy.orm import Session

import core.contracts.nintendo_wifi_connection.pokemon_validation_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from core.contracts.nintendo_wifi_connection.pokemon_validation_results import (
    PokemonValidationResult,
)

from .data import _tail, valid_record
from .requests import PokemonValidationRequest
from .responses import PokemonValidationResponse


class PokemonValidationHandler(HandlerBase[PokemonValidationRequest]):
    _request: PokemonValidationRequest
    _result: PokemonValidationResult
    response: PokemonValidationResponse

    def _request_check(self) -> None:
        self._error = self._request.check()

    def _data_operate(self) -> None:
        if self._error:
            self._result = PokemonValidationResult(status=self._error)
            return
        if self._request.data.path == "/" and self._request.data.method in (
            "GET",
            "HEAD",
        ):
            self._result = PokemonValidationResult(
                body=b"ok", headers={"Content-Type": "text/plain; charset=utf-8"}
            )
            return
        self._result = self._process(self._session, self._request.data)

    def _process(
        self, db: Session, request: fnt.PokemonValidationRequest
    ) -> PokemonValidationResult:
        if request.path != "/pokemon/validate":
            return PokemonValidationResult(status=404)
        if request.method != "POST":
            return PokemonValidationResult(status=405)
        try:
            tail = _tail()
        except ValueError:
            return PokemonValidationResult(status=503)
        results = bytearray([0])
        for record in request.records:
            valid = valid_record(record)
            if not valid:
                results[0] = 1
            results.extend(bytes(4) if valid else b"\0\0\0\x3c")
        return PokemonValidationResult(
            body=bytes(results) + tail, headers={"Content-Type": "text/plain"}
        )
