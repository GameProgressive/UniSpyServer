from ..abstractions.contracts import ResponseBase
from . import results


class BrigadesResponse(ResponseBase):
    _result: results.BrigadesResult

    def __init__(self, result: results.BrigadesResult) -> None:
        assert isinstance(result, results.BrigadesResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result
