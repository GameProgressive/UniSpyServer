from typing import Generic, TypeVar

import core.contracts.base as core
from core.contracts.game_status.enums import CommandName

LocalId = TypeVar("LocalId", bound=int | None)


class RequestBase(core.RequestBase, Generic[core.Raw, core.Command, LocalId]):
    command_name: CommandName
    raw_request: str
    local_id: LocalId
    request_dict: dict[str, str]


class ResultBase(core.ResultBase):
    local_id: int
    pass
