import core.contracts.base as core
from core.contracts.presence_search_player.enums import (
    CommandName,
)


class RequestBase(core.RequestBase):
    request_dict: dict[str, str]
    raw_request: str
    command_name: CommandName
    operation_id: int
    namespace_id: int


class ResultBase(core.ResultBase):
    pass
