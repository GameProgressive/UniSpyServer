from core.contracts.gateway import Response

from ..abstractions.contracts import ResponseBase
from . import results


class Team17Response(ResponseBase):
    _result: results.Team17Result

    def __init__(self, result: results.Team17Result) -> None:
        assert isinstance(result, results.Team17Result)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = Response.model_validate(
            self._result, from_attributes=True
        )
