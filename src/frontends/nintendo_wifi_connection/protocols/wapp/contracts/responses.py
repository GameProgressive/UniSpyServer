from core.contracts.nintendo_wifi_connection.http import Response

from ..abstractions.contracts import ResponseBase
from . import results


class WAPPResponse(ResponseBase):
    _result: results.WAPPResult

    def __init__(self, result: results.WAPPResult) -> None:
        assert isinstance(result, results.WAPPResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = Response.model_validate(
            self._result, from_attributes=True
        )
