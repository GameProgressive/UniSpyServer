from core.contracts.nintendo_wifi_connection.http import Response

from ..abstractions.contracts import ResponseBase
from . import results


class PokemonGlobalTerminalResponse(ResponseBase):
    _result: results.PokemonGlobalTerminalResult

    def __init__(self, result: results.PokemonGlobalTerminalResult) -> None:
        assert isinstance(result, results.PokemonGlobalTerminalResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = Response.model_validate(
            self._result, from_attributes=True
        )
