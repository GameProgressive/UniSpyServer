from core.contracts.gateway import Response

from ..abstractions.contracts import ResponseBase
from . import results


class PTResponse(ResponseBase):
    _result: results.PTResult

    def __init__(self, result: results.PTResult) -> None:
        assert isinstance(result, results.PTResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = Response.model_validate(
            self._result, from_attributes=True
        )
