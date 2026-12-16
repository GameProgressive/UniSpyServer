import core.contracts.base as core
from core.contracts.natneg.enums import (
    CommandName,
    NatClientIndex,
    NatPortType,
    ResponseType,
)

MAGIC_DATA = b"\xfd\xfc\x1e\x66\x6a\xb2"


class RequestBase(core.RequestBase):
    version: int
    cookie: int
    """
    byteorder: big
    """
    command_name: CommandName
    raw_request: bytes


class ResultBase(core.ResultBase):
    packet_type: ResponseType
    version: int
    cookie: int
    pass


class CommonRequestBase(RequestBase):
    client_index: NatClientIndex
    use_game_port: bool
    port_type: NatPortType


class CommonResultBase(ResultBase):
    public_ip_addr: str
    public_port: int
    port_type: NatPortType
    client_index: NatClientIndex
    use_game_port: bool
