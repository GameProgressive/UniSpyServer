from core.contracts.nintendo_wifi_connection.http import Response

from ..abstractions.contracts import ResponseBase
from . import results


class PokemonGlobalTerminalResponse(ResponseBase):
    _result: results.PokemonGlobalTerminalResult

    def __init__(self, result: results.PokemonGlobalTerminalResult) -> None:
        assert isinstance(result, results.PokemonGlobalTerminalResult)
        super().__init__(result)

    def build(self) -> None:
        from .encoding import encode

        if self._result.sequence is not None:
            self.sending_buffer = self._result
            return
        if self._result.status == 200:
            self._result.body = encode(self._result)
        self.sending_buffer = Response.model_validate(
            self._result, from_attributes=True
        )
