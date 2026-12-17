from ..abstractions.contracts import ResponseBase
from . import results


class SVOResponse(ResponseBase):
    _result: results.SVOResult

    def __init__(self, result: results.SVOResult) -> None:
        assert isinstance(result, results.SVOResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result
