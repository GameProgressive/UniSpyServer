import time
from typing import Literal

from pydantic import BaseModel, Field, PositiveInt


ClanEvent = Literal["message", "membership_changed", "removed"]


class ClanNotice(BaseModel):
    sender: PositiveInt
    namespace: int
    recipients: list[PositiveInt] = Field(min_length=1, max_length=256)
    event: ClanEvent
    message: str = Field(default="", max_length=4096)
    timestamp: int = Field(default_factory=lambda: int(time.time()))
