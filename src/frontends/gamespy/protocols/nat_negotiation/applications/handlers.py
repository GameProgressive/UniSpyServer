import socket
from ipaddress import IPv4Address
from time import monotonic

from core.contracts.relay import CreateRelay
from core.settings import runtime_options
from frontends.relay.allocation import post_allocation

from ..abstractions.handler import CmdHandlerBase
from ..aggregates.enums import (
    CommandName,
    ConnectPacketStatus,
)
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
from ..contracts.responses import (
    AddressCheckResponse,
    ConnectResponse,
    ErcAckResponse,
    InitResponse,
    NatifyResponse,
)
from ..contracts.results import (
    AddressCheckResult,
    ConnectResult,
    ErtAckResult,
    InitResult,
    NatifyResult,
)
from .client import Client
from .preinit import pending


class AddressCheckHandler(CmdHandlerBase):
    _request: AddressCheckRequest
    _result: AddressCheckResult
    _response: AddressCheckResponse

    def __init__(self, client: Client, request: AddressCheckRequest) -> None:
        assert isinstance(client, Client)
        assert isinstance(request, AddressCheckRequest)
        super().__init__(client, request)
        self._is_uploading = False

    def _response_construct(self) -> None:
        """
        address check did not require restapi backend, \n
        just send the remote ip back to the client
        """
        self._result = AddressCheckResult(
            public_ip_addr=self._client.connection.remote_ip,
            public_port=self._client.connection.remote_port,
            version=self._request.version,
            cookie=self._request.cookie,
            client_index=self._request.client_index,
            use_game_port=self._request.use_game_port,
            port_type=self._request.port_type,
        )
        self._result.public_ip_addr = self._client.connection.remote_ip
        self._result.public_port = self._client.connection.remote_port
        self._response = AddressCheckResponse(self._result)


class ConnectAckHandler(CmdHandlerBase):
    _request: ConnectAckRequest

    def __init__(self, client: Client, request: ConnectAckRequest) -> None:
        assert isinstance(request, ConnectAckRequest)
        super().__init__(client, request)
        self._is_uploading = False

    def _response_construct(self) -> None:
        self._client.log_info(
            f"client: {self._client.connection.remote_ip} index:{self._request.client_index} is received the connect packet."
        )


class PingHandler(CmdHandlerBase):
    _client: Client
    _request: PingRequest

    def _data_operate(self):
        self._client.deliver(self._request.raw_request, self._request.cookie)


class GameTrafficHandler(CmdHandlerBase):
    _client: Client
    _request: GameTrafficRequest

    def _data_operate(self):
        self._client.deliver(self._request.raw_request, None)


class ConnectHandler(CmdHandlerBase):
    _client: Client

    def _advertised_ip(self) -> str:
        ip = IPv4Address(
            runtime_options.get("UNISPY_NATNEG_PUBLIC_IP")
            or self._client.server_config.listening_address
        )
        if not ip.is_unspecified:
            return str(ip)
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(
                (self._client.connection.remote_ip, self._client.connection.remote_port)
            )
            return probe.getsockname()[0]

    _request: ConnectRequest
    _result: ConnectResult
    _response: ConnectResponse

    def _prepare_data(self):
        super()._prepare_data()
        data = self._temp_data["data"]
        data["remote_relay"] = bool(runtime_options.get("UNISPY_URS_API_URL"))

    def __init__(self, client: Client, request: ConnectRequest) -> None:
        assert isinstance(request, ConnectRequest)
        super().__init__(client, request)

    def _response_construct(self) -> None:
        from ..helpers import select_route

        select_route(self._result)
        if not self._result.is_both_client_ready:
            self._client.log_warn(
                f"init cache is not enough for cookie: {self._request.cookie}"
            )
            return
        if self._result.relay_peers is not None:
            try:
                if self._result.remote_relay:
                    route = post_allocation(
                        CreateRelay(
                            kind="natneg",
                            label=f"natneg:{self._result.cookie & 0xFFFFFFFF:08x}",
                            reuse_label=True,
                            participants=[
                                f"{ip}:{port}" for ip, port in self._result.relay_peers
                            ],
                            max_participants=2,
                        )
                    )
                    if not route:
                        raise OSError("Remote relay unavailable")
                    _, self._result.ip, self._result.port = route
                    return super()._response_construct()
                if not self._client.relay:
                    raise OSError("Missing NATNEG listener")
                ip = self._advertised_ip()
                self._result.port = self._client.relay.reserve(
                    self._result.cookie, self._result.relay_peers
                )
                self._result.ip = ip
            except (ValueError, OSError) as exc:
                self._client.log_warn(str(exc))
                self._result.status = ConnectPacketStatus.INIT_PACKET_TIMEOUT
                self._result.ip, self._result.port = "0.0.0.0", 0
        super()._response_construct()


class ErtAckHandler(CmdHandlerBase):
    _request: ErtAckRequest
    _response: ErcAckResponse

    def __init__(self, client: Client, request: ErtAckRequest) -> None:
        assert isinstance(request, ErtAckRequest)
        super().__init__(client, request)

    def _data_operate(self) -> None:
        """
        Natneg require fast response, so we do not wait for upload data.
        """
        self._result = ErtAckResult(
            public_ip_addr=self._client.connection.remote_ip,
            public_port=self._client.connection.remote_port,
            version=self._request.version,
            cookie=self._request.cookie,
            client_index=self._request.client_index,
            use_game_port=self._request.use_game_port,
            port_type=self._request.port_type,
        )


class InitHandler(CmdHandlerBase):
    """
    In init process, we need response the initresponse first to make client not timeout
    """

    _request: InitRequest
    _client: Client
    # _result: InitResult
    # _response: InitResponse

    def __init__(self, client: Client, request: InitRequest) -> None:
        assert isinstance(request, InitRequest)
        super().__init__(client, request)

    def _response_construct(self):
        """
        Natneg require fast response, so we do not wait for upload data.
        """
        self._result = InitResult(
            public_ip_addr=self._client.connection.remote_ip,
            public_port=self._client.connection.remote_port,
            version=self._request.version,
            cookie=self._request.cookie,
            client_index=self._request.client_index,
            use_game_port=self._request.use_game_port,
            port_type=self._request.port_type,
        )

        self._response = InitResponse(self._result)

    def handle(self) -> None:
        try:
            # we first log this class
            self._log_current_class()
            # then we handle it
            self._request_check()
            self._response_construct()
            # first send the response
            if self._response is None:
                return
            self._response_send()
            # then send to backends
            self._data_operate()
            self._invoke_connect()
        except Exception as ex:
            self._handle_exception(ex)

    def _invoke_connect(self) -> None:
        request = ConnectRequest(
            version=self._request.version,
            command_name=CommandName.CONNECT,
            cookie=self._request.cookie,
            port_type=self._request.port_type,
            client_index=self._request.client_index,
            use_game_port=self._request.use_game_port,
            raw_request=self._request.raw_request,
        )
        handler = ConnectHandler(self._client, request)
        handler.handle()


class NatifyHandler(CmdHandlerBase):
    _request: NatifyRequest

    def __init__(self, client: Client, request: NatifyRequest) -> None:
        assert isinstance(request, NatifyRequest)
        super().__init__(client, request)
        self._is_uploading = False

    def _response_construct(self):
        """
        Natneg require fast response, so we do not wait for upload data.
        """
        self._result = NatifyResult(
            public_ip_addr=self._client.connection.remote_ip,
            public_port=self._client.connection.remote_port,
            version=self._request.version,
            cookie=self._request.cookie,
            client_index=self._request.client_index,
            use_game_port=self._request.use_game_port,
            port_type=self._request.port_type,
        )
        self._response = NatifyResponse(self._result)


class ReportHandler(CmdHandlerBase):
    _request: ReportRequest

    def __init__(self, client: Client, request: ReportRequest) -> None:
        assert isinstance(request, ReportRequest)
        super().__init__(client, request)


class PreInitHandler(CmdHandlerBase):
    _client: Client
    _request: PreInitRequest

    def _data_operate(self) -> None:
        for client, ack in pending.receive(
            self._request.raw_request, self._client, monotonic()
        ):
            client.log_network_sending(ack)
            client.connection.send(ack)
