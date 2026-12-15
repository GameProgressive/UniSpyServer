from core.contracts.server_browser.v1.base import (
    RequestBase,
)
from core.contracts.server_browser.v1.enums import Modifier


class ValidateRequest(RequestBase):
    game_name: str
    game_version: str
    validate_data: str
    enctype: str
    query_id: str
    version: str


class ServerListRequest(RequestBase):
    modifier: Modifier
    filter: str | None
    game_name: str
