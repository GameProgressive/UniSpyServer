from ..abstractions.contracts import ResponseBase
from . import results


class PokemonGlobalTerminalResponse(ResponseBase):
    _result: results.PokemonGlobalTerminalResult

    def __init__(self, result: results.PokemonGlobalTerminalResult) -> None:
        assert isinstance(result, results.PokemonGlobalTerminalResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result
