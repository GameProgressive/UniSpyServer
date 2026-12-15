import core.contracts.base as lib
from core.contracts.presence_search_player.enums import (
    CommandName,
)


class RequestBase(lib.RequestBase):
    request_dict: dict[str, str]
    raw_request: str
    command_name: CommandName
    operation_id: int
    namespace_id: int


class ResultBase(lib.ResultBase):
    pass
