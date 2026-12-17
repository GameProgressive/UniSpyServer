from core.contracts.gateway import Response

from ..abstractions.contracts import ResponseBase
from . import results


class NWMasterResponse(ResponseBase):
    _result: results.NWMasterResult

    def __init__(self, result: results.NWMasterResult) -> None:
        assert isinstance(result, results.NWMasterResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = Response.model_validate(
            self._result, from_attributes=True
        )
