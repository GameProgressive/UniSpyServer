from ..abstractions.contracts import ResponseBase
from . import results


class Direct2GameResponse(ResponseBase):
    _result: results.Direct2GameResult

    def __init__(self, result: results.Direct2GameResult) -> None:
        assert isinstance(result, results.Direct2GameResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result
