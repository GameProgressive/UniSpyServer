from core.contracts.nintendo_wifi_connection.http import Response

from ..abstractions.contracts import ResponseBase
from . import results


class DLS1Response(ResponseBase):
    _result: results.DLS1Result

    def __init__(self, result: results.DLS1Result) -> None:
        assert isinstance(result, results.DLS1Result)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = Response.model_validate(
            self._result, from_attributes=True
        )
