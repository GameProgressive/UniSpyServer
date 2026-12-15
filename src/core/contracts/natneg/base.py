import core.contracts.base as lib
from core.contracts.natneg.enums import (
    CommandName,
    NatClientIndex,
    NatPortType,
    ResponseType,
)

MAGIC_DATA = b"\xfd\xfc\x1e\x66\x6a\xb2"


class RequestBase(lib.RequestBase):
    version: int
    cookie: int
    """
    byteorder: big
    """
    command_name: CommandName
    raw_request: bytes


class ResultBase(lib.ResultBase):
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
