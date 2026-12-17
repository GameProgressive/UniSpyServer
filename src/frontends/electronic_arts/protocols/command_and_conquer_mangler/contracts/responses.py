from core.contracts.gateway import Response

from ..abstractions.contracts import ResponseBase
from . import results


class CNCManglerResponse(ResponseBase):
    _result: results.CNCManglerResult

    def __init__(self, result: results.CNCManglerResult) -> None:
        assert isinstance(result, results.CNCManglerResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = Response.model_validate(
            self._result, from_attributes=True
        )
