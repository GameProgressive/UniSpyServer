import core.contracts.base as core

from .enums import (
    CommndName,
    PacketType,
)


class RequestBase(core.RequestBase):
    instant_key: str
    command_name: CommndName
    raw_request: bytes


class ResultBase(core.ResultBase):
    packet_type: PacketType
    command_name: CommndName
    instant_key: str
