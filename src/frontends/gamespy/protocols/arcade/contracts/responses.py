from ..abstractions.contracts import ResponseBase
from . import results


class ArcadeResponse(ResponseBase):
    _result: results.ArcadeResult

    def __init__(self, result: results.ArcadeResult) -> None:
        assert isinstance(result, results.ArcadeResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result
