from ..abstractions.contracts import ResponseBase
from . import results


class NASResponse(ResponseBase):
    _result: results.NASResult

    def __init__(self, result: results.NASResult) -> None:
        assert isinstance(result, results.NASResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result
