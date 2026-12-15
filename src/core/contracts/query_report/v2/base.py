import core.contracts.base as lib
from core.contracts.query_report.v2.enums import (
    CommndName,
    PacketType,
)

MAGIC_DATA = [0xFE, 0xFD]


class RequestBase(lib.RequestBase):
    instant_key: str
    command_name: CommndName
    raw_request: bytes


class ResultBase(lib.ResultBase):
    packet_type: PacketType
    command_name: CommndName
    instant_key: str
