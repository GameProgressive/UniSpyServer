from ..abstractions.contracts import ResponseBase
from . import results


class DNASResponse(ResponseBase):
    _result: results.DNASResult

    def __init__(self, result: results.DNASResult) -> None:
        assert isinstance(result, results.DNASResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result
