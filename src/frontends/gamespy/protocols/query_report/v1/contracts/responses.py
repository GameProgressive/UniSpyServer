from ..abstractions.contracts import (
    ResponseBase,
)
from ..aggregates.enums import ServerStatus
from .results import (
    HeartbeatPreResult,
)


class HeartbeatPreResponse(ResponseBase):
    _result: HeartbeatPreResult

    def build(self) -> None:
        self.sending_buffer = "\\status\\"
