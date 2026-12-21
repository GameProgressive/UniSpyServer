from pydantic import BaseModel

from .base import (
    CommonResultBase,
    ResultBase,
)
from .enums import (
    ConnectPacketStatus,
    NatClientIndex,
    NatPortType,
    PreInitState,
    ResponseType,
)


class AddressCheckResult(CommonResultBase):
    packet_type: ResponseType = ResponseType.ADDRESS_REPLY


class Observation(BaseModel):
    cookie: int
    version: int
    port_type: NatPortType
    client_index: NatClientIndex
    use_game_port: bool = False
    private_ip: str
    private_port: int
    public_ip: str
    public_port: int
    local: bool = False


class ConnectResult(ResultBase):
    observations: tuple[list[Observation], list[Observation]] | None = None
    relay_allowed: bool = False
    prior_failure: bool = False
    remote_relay: bool = False
    is_both_client_ready: bool
    relay_peers: tuple[tuple[str, int], tuple[str, int]] | None = None
    status: ConnectPacketStatus | None
    ip: str | None
    port: int | None
    packet_type: ResponseType = ResponseType.CONNECT


class InitResult(CommonResultBase):
    packet_type: ResponseType = ResponseType.INIT_ACK


class ErtAckResult(InitResult):
    packet_type: ResponseType = ResponseType.ERT_ACK


class NatifyResult(CommonResultBase):
    packet_type: ResponseType = ResponseType.ERT_TEST


class PreInitResult(ResultBase):
    client_index: int
    state: PreInitState
    client_id: int
    packet_type: ResponseType = ResponseType.PRE_INIT_ACK
    state = PreInitState.READY


class ReportResult(ResultBase):
    packet_type: ResponseType = ResponseType.REPORT_ACK
