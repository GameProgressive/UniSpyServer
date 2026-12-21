from core.contracts.gateway import Response

from ..abstractions.contracts import ResponseBase
from . import results


class CNCOnlineResponse(ResponseBase):
    _result: results.CNCOnlineResult

    def __init__(self, result: results.CNCOnlineResult) -> None:
        assert isinstance(result, results.CNCOnlineResult)
        super().__init__(result)

    def build(self) -> None:
        if self._result.modified:
            self._result.headers["Last-Modified"] = self._result.modified
        self.sending_buffer = Response.model_validate(
            self._result, from_attributes=True
        )
