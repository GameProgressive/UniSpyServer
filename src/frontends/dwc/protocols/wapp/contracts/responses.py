from ..abstractions.contracts import ResponseBase
from . import results


class WAPPResponse(ResponseBase):
    _result: results.WAPPResult

    def __init__(self, result: results.WAPPResult) -> None:
        assert isinstance(result, results.WAPPResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result
