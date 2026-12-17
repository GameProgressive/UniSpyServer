from core.contracts.gateway import Response

from ..abstractions.contracts import ResponseBase
from . import results


class BlazeRedirectorResponse(ResponseBase):
    _result: results.BlazeRedirectorResult

    def __init__(self, result: results.BlazeRedirectorResult) -> None:
        assert isinstance(result, results.BlazeRedirectorResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = Response.model_validate(
            self._result, from_attributes=True
        )
