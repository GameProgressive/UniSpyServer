from core.contracts.nintendo_wifi_connection.http import Response

from ..abstractions.contracts import ResponseBase
from . import results


class PokemonValidationResponse(ResponseBase):
    _result: results.PokemonValidationResult

    def __init__(self, result: results.PokemonValidationResult) -> None:
        assert isinstance(result, results.PokemonValidationResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = Response.model_validate(
            self._result, from_attributes=True
        )
