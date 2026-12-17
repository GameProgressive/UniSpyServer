from ..abstractions.contracts import ResponseBase
from . import results


class WiiConnect24Response(ResponseBase):
    _result: results.WiiConnect24Result

    def __init__(self, result: results.WiiConnect24Result) -> None:
        assert isinstance(result, results.WiiConnect24Result)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result
