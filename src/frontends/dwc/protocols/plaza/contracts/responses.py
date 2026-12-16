from ..abstractions.contracts import ResponseBase
from . import results


class PokemonPlazaResponse(ResponseBase):
    _result: results.PokemonPlazaResult

    def __init__(self, result: results.PokemonPlazaResult) -> None:
        assert isinstance(result, results.PokemonPlazaResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result
