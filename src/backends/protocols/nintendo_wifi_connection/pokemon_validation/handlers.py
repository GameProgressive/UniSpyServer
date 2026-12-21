"""Gen V random matchup and GTS soft validation of encrypted party records."""

from backends.library.abstractions.handler_base import HandlerBase
from core.contracts.nintendo_wifi_connection.pokemon_validation_results import (
    PokemonValidationResult,
)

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
        self._result = PokemonValidationResult(status=404)
