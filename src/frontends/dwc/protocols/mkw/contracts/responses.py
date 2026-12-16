from ..abstractions.contracts import ResponseBase
from . import results


class MKWRaceResponse(ResponseBase):
    _result: results.MKWRaceResult

    def __init__(self, result: results.MKWRaceResult) -> None:
        assert isinstance(result, results.MKWRaceResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result
