from typing import Generic, TypeVar

import core.contracts.base as core
from core.contracts.presence_connection_manager.enums import (
    CommandName,
)

OperationId = TypeVar("OperationId", bound=int)
Packet = TypeVar("Packet", bound=str)
Command = TypeVar("Command", bound=CommandName)


class RequestBase(
    core.RequestBase, Generic[core.Raw, core.Command, OperationId, Packet, Command]
):
    command_name: Command
    operation_id: OperationId
    """
    todo some request do not have operation id we just set it to 0 as default
    todo check this in future
    """
    raw_request: Packet
    request_dict: dict[str, str]


class ResultBase(core.ResultBase):
    operation_id: int
    pass
