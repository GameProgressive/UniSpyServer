from core.contracts.gateway import Response

from ..abstractions.contracts import ResponseBase
from . import results


class BlazeRedirectorResponse(ResponseBase):
    _result: results.BlazeRedirectorResult

    def __init__(self, result: results.BlazeRedirectorResult) -> None:
        assert isinstance(result, results.BlazeRedirectorResult)
        super().__init__(result)

    def build(self) -> None:
        from .codec import instance_payload

        if self._result.endpoint:
            try:
                self._result.body = instance_payload(*self._result.endpoint)
            except ValueError:
                self.sending_buffer = Response(status=503, close=True)
                return
        self.sending_buffer = Response.model_validate(
            self._result, from_attributes=True
        )
