from core.contracts.gateway import Response

from ..abstractions.contracts import ResponseBase
from . import results


class BFMCResponse(ResponseBase):
    _result: results.BFMCResult

    def __init__(self, result: results.BFMCResult) -> None:
        assert isinstance(result, results.BFMCResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = Response.model_validate(
            self._result, from_attributes=True
        )
