from core.contracts.query_report.v1.base import (
    ResultBase,
)
from core.contracts.query_report.v1.enums import ServerStatus


class HeartbeatPreResult(ResultBase):
    status: ServerStatus
    game_name: str
