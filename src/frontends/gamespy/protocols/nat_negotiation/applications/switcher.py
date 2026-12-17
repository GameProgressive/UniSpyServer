from frontends.gamespy.library.abstractions.switcher import SwitcherBase

from ..abstractions.contracts import MAGIC_DATA
from ..abstractions.handler import CmdHandlerBase
from ..aggregates.enums import CommandName
from ..contracts.requests import (
    AddressCheckRequest,
    ConnectAckRequest,
    ConnectRequest,
    ErtAckRequest,
    GameTrafficRequest,
    InitRequest,
    NatifyRequest,
    PingRequest,
    PreInitRequest,
    ReportRequest,
)
from .client import Client
from .handlers import (
    AddressCheckHandler,
    ConnectAckHandler,
    ConnectHandler,
    ErtAckHandler,
    GameTrafficHandler,
    InitHandler,
    NatifyHandler,
    PingHandler,
    ReportHandler,
)


class Switcher(SwitcherBase):
    _raw_request: bytes
    _client: Client

    def __init__(self, client: Client, raw_request: bytes) -> None:
        super().__init__(client, raw_request)
        assert issubclass(type(client), Client)
        assert isinstance(raw_request, bytes)

    def _process_raw_request(self) -> None:
        raw = self._raw_request
        if not raw.startswith(MAGIC_DATA):
            if raw and self._client.relay:
                self._requests.append((CommandName.RELAY_MSG, raw))
            return
        if len(raw) < 12:
            return
        try:
            name = CommandName(raw[7])
        except ValueError:
            return
        if name == CommandName.PING:
            if len(raw) == 20:
                self._requests.append((name, raw))
            return
        relay = self._client.relay
        if name != CommandName.RELAY_MSG and (
            not relay or self._client.udp_socket is relay.main
        ):
            self._requests.append((name, raw))

    def _create_cmd_handlers(
        self, name: object, raw_request: object
    ) -> CmdHandlerBase | None:
        assert isinstance(name, CommandName)
        assert isinstance(raw_request, bytes)
        match name:
            case CommandName.PING:
                return PingHandler(self._client, PingRequest.gs_parse(raw_request))
            case CommandName.RELAY_MSG:
                return GameTrafficHandler(
                    self._client, GameTrafficRequest.gs_parse(raw_request)
                )
            case CommandName.NATIFY_REQUEST:
                return NatifyHandler(self._client, NatifyRequest.gs_parse(raw_request))
            case CommandName.INIT:
                return InitHandler(self._client, InitRequest.gs_parse(raw_request))
            # case RequestType.
            case CommandName.ERT_ACK:
                return ErtAckHandler(self._client, ErtAckRequest.gs_parse(raw_request))
            case CommandName.CONNECT:
                return ConnectHandler(
                    self._client, ConnectRequest.gs_parse(raw_request)
                )
            case CommandName.CONNECT_ACK:
                return ConnectAckHandler(
                    self._client, ConnectAckRequest.gs_parse(raw_request)
                )
            case CommandName.ADDRESS_CHECK:
                return AddressCheckHandler(
                    self._client, AddressCheckRequest.gs_parse(raw_request)
                )
            case CommandName.REPORT:
                return ReportHandler(self._client, ReportRequest.gs_parse(raw_request))
            case CommandName.PRE_INIT:
                from .preinit import PreInitHandler

                if len(raw_request) < 18 or raw_request[12] > 1:
                    return None
                return PreInitHandler(
                    self._client, PreInitRequest.gs_parse(raw_request)
                )
            case _:
                return None
