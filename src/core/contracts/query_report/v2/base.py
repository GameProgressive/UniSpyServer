import core.contracts.base as core
from core.contracts.query_report.v2.enums import (
    CommndName,
    PacketType,
)

MAGIC_DATA = [0xFE, 0xFD]


class RequestBase(core.RequestBase):
    instant_key: str
    command_name: CommndName
    raw_request: bytes


class ResultBase(core.ResultBase):
    packet_type: PacketType
    command_name: CommndName
    instant_key: str
