from typing import final

from core.contracts.query_report.enums import GameServerStatus
from frontends.gamespy.protocols.query_report.applications.probe import reachable

from ..abstractions.handler import (
    CmdHandlerBase,
)
from ..contracts.requests import (
    AvaliableRequest,
    ChallengeRequest,
    ClientMessageAckRequest,
    ClientMessageRequest,
    EchoRequest,
    HeartbeatRequest,
    KeepAliveRequest,
)
from ..contracts.responses import (
    AvailableResponse,
    ChallengeResponse,
    ClientMessageResponse,
    HeartbeatResponse,
)
from ..contracts.results import (
    AvailableResult,
    ChallengeResult,
    ClientMessageResult,
    HeartbeatResult,
)
from .client import Client


@final
class AvailableHandler(CmdHandlerBase):
    _request: AvaliableRequest

    def __init__(self, client: Client, request: AvaliableRequest) -> None:
        assert isinstance(request, AvaliableRequest)
        super().__init__(client, request)

    def _response_construct(self):
        self._result = AvailableResult(
            command_name=self._request.command_name,
            instant_key=self._request.instant_key,
        )
        self._response = AvailableResponse(self._result)


@final
class ChallengeHanler(CmdHandlerBase):
    _request: ChallengeRequest
    _result: ChallengeResult

    def __init__(self, client: Client, request: ChallengeRequest) -> None:
        assert isinstance(request, ChallengeRequest)
        super().__init__(client, request)
        self._result_cls = ChallengeResult
        self._response_cls = ChallengeResponse


@final
class ClientMessageAckHandler(CmdHandlerBase):
    def __init__(self, client: Client, request: ClientMessageAckRequest) -> None:
        assert isinstance(request, ClientMessageAckRequest)
        super().__init__(client, request)

    def _response_construct(self):
        self._client.log_info("Get client message ack")


@final
class ClientMessageHandler(CmdHandlerBase):
    _request: ClientMessageRequest
    _result: ClientMessageResult
    _response: ClientMessageResponse

    def __init__(self, client: Client, request: ClientMessageRequest) -> None:
        assert isinstance(request, ClientMessageRequest)
        super().__init__(client, request)


@final
class EchoHandler(CmdHandlerBase):
    def __init__(self, client: Client, request: EchoRequest) -> None:
        assert isinstance(request, EchoRequest)
        super().__init__(client, request)


@final
class HeartbeatHandler(CmdHandlerBase):
    _request: HeartbeatRequest

    def _data_operate(self) -> None:
        peer = self._client.connection
        if self._request.status != GameServerStatus.SHUTDOWN and not reachable(
            peer.remote_ip, peer.remote_port, 2
        ):
            self._is_uploading = False
            self._client.log_warn("QR2 return-path check failed")
            return
        super()._data_operate()

    def __init__(self, client: Client, request: HeartbeatRequest) -> None:
        assert isinstance(request, HeartbeatRequest)
        super().__init__(client, request)

    def _response_construct(self) -> None:
        if not self._is_uploading:
            return
        self._result = HeartbeatResult(
            remote_ip=self._client.connection.remote_ip,
            remote_port=self._client.connection.remote_port,
            instant_key=self._request.instant_key,
            command_name=self._request.command_name,
        )
        self._response = HeartbeatResponse(self._result)


@final
class KeepAliveHandler(CmdHandlerBase):
    _request: KeepAliveRequest

    def _data_operate(self) -> None:
        peer = self._client.connection
        if reachable(peer.remote_ip, peer.remote_port, 2):
            super()._data_operate()

    def __init__(self, client: Client, request: KeepAliveRequest) -> None:
        assert isinstance(request, KeepAliveRequest)
        super().__init__(client, request)
