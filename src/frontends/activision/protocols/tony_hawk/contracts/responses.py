from core.contracts.gateway import Response

from ..abstractions.contracts import ResponseBase
from . import results


class TonyHawkResponse(ResponseBase):
    _result: results.TonyHawkResult

    def __init__(self, result: results.TonyHawkResult) -> None:
        assert isinstance(result, results.TonyHawkResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = Response.model_validate(
            self._result, from_attributes=True
        )
