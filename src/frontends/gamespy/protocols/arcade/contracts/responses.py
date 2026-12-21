from core.contracts.gateway import Response

from ..abstractions.contracts import ResponseBase
from . import results


class ArcadeResponse(ResponseBase):
    _result: results.ArcadeResult

    def __init__(self, result: results.ArcadeResult) -> None:
        assert isinstance(result, results.ArcadeResult)
        super().__init__(result)

    def build(self) -> None:
        from .catalog import encode

        self._result.body = encode(self._result)
        if len(self._result.body) > 16 * 1024**2:
            self.sending_buffer = Response(status=503)
            return
        self.sending_buffer = Response.model_validate(
            self._result, from_attributes=True
        )
