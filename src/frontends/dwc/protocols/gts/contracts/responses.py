from ..abstractions.contracts import ResponseBase
from . import results


class PokemonGTSResponse(ResponseBase):
    _result: results.PokemonGTSResult

    def __init__(self, result: results.PokemonGTSResult) -> None:
        assert isinstance(result, results.PokemonGTSResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result
