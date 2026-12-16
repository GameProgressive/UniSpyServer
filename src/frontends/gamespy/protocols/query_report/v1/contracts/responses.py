from ..abstractions.contracts import (
    ResponseBase,
)
from ..aggregates.enums import ServerStatus
from .results import (
    HeartbeatPreResult,
)


class HeartbeatPreResponse(ResponseBase):
    _result: HeartbeatPreResult

    def __init__(self, result: HeartbeatPreResult) -> None:
        assert isinstance(result, HeartbeatPreResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = "\\status\\"
