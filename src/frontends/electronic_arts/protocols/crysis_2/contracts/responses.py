from core.contracts.gateway import Response

from ..abstractions.contracts import ResponseBase
from . import results


class Crysis2Response(ResponseBase):
    _result: results.Crysis2Result

    def __init__(self, result: results.Crysis2Result) -> None:
        assert isinstance(result, results.Crysis2Result)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = Response.model_validate(
            self._result, from_attributes=True
        )
