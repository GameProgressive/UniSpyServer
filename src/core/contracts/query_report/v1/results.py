from .base import (
    ResultBase,
)
from .enums import ServerStatus


class HeartbeatPreResult(ResultBase):
    status: ServerStatus
    game_name: str
