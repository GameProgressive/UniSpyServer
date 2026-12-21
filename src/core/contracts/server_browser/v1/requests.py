from pydantic import Field

from .base import (
    RequestBase,
)
from .enums import Modifier


class ValidateRequest(RequestBase):
    game_name: str
    game_version: str
    validate_data: str
    enctype: str
    query_id: str
    version: str


class ServerListRequest(RequestBase):
    channels: dict[int, tuple[str, str]] = Field(default_factory=dict)
    modifier: Modifier
    filter: str | None
    game_name: str
