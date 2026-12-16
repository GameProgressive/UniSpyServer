from ..abstractions.contracts import ResponseBase
from . import results


class CNCOnlineResponse(ResponseBase):
    _result: results.CNCOnlineResult

    def __init__(self, result: results.CNCOnlineResult) -> None:
        assert isinstance(result, results.CNCOnlineResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result
