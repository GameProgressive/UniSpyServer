from .base import (
    CommonRequestBase,
    RequestBase,
)
from .enums import (
    NatClientIndex,
    NatPortMappingScheme,
    NatType,
)


class AddressCheckRequest(CommonRequestBase):
    pass


class PingRequest(RequestBase):
    ip: str
    port: int
    got_your_data: bool
    is_finished: bool


class ConnectAckRequest(RequestBase):
    client_index: NatClientIndex


class ConnectRequest(CommonRequestBase):
    """
    Server will send this request to client to let them connect to each other
    """


class ErtAckRequest(CommonRequestBase):
    pass


class InitRequest(CommonRequestBase):
    game_name: str | None
    private_ip: str
    private_port: int


class NatifyRequest(CommonRequestBase):
    pass


class PreInitRequest(RequestBase):
    state: int
    """
    todo check the type of state
    """
    target_cookie: int
    client_index: NatClientIndex


class ReportRequest(CommonRequestBase):
    is_nat_success: bool
    game_name: str
    nat_type: NatType
    mapping_scheme: NatPortMappingScheme


class GameTrafficRequest(RequestBase):
    """Opaque game datagram routed by its socket binding."""
