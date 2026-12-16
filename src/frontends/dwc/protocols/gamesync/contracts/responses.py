from ..abstractions.contracts import ResponseBase
from . import results


class PokemonGameSyncResponse(ResponseBase):
    _result: results.PokemonGameSyncResult

    def __init__(self, result: results.PokemonGameSyncResult) -> None:
        assert isinstance(result, results.PokemonGameSyncResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result
