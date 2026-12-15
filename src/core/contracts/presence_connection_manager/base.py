from typing import Generic, TypeVar

import core.contracts.base as lib
from core.contracts.presence_connection_manager.enums import (
    CommandName,
)

OperationId = TypeVar("OperationId", bound=int)
Packet = TypeVar("Packet", bound=str)
Command = TypeVar("Command", bound=CommandName)


class RequestBase(
    lib.RequestBase, Generic[lib.Raw, lib.Command, OperationId, Packet, Command]
):
    command_name: Command
    operation_id: OperationId
    """
    todo some request do not have operation id we just set it to 0 as default
    todo check this in future
    """
    raw_request: Packet
    request_dict: dict[str, str]


class ResultBase(lib.ResultBase):
    operation_id: int
    pass
