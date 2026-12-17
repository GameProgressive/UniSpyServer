from ..abstractions.contracts import ResponseBase
from . import results


class GameStats2Response(ResponseBase):
    _result: results.GameStats2Result

    def __init__(self, result: results.GameStats2Result) -> None:
        assert isinstance(result, results.GameStats2Result)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result
