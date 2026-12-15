from typing import Generic, TypeVar

import core.contracts.base as lib
from core.contracts.game_status.enums import CommandName

LocalId = TypeVar("LocalId", bound=int | None)


class RequestBase(lib.RequestBase, Generic[lib.Raw, lib.Command, LocalId]):
    command_name: CommandName
    raw_request: str
    local_id: LocalId
    request_dict: dict[str, str]


class ResultBase(lib.ResultBase):
    local_id: int
    pass
