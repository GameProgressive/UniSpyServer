from frontends.gamespy.library.abstractions.client import ClientBase
from frontends.gamespy.protocols.game_traffic_relay.abstractions.contracts import (
    RequestBase,
)
from frontends.gamespy.protocols.game_traffic_relay.abstractions.handler import (
    CmdHandlerBase,
)
from frontends.gamespy.protocols.game_traffic_relay.applications.client import Client
from frontends.gamespy.protocols.game_traffic_relay.contracts.requests import (
    MessageRelayRequest,
)
from frontends.gamespy.protocols.natneg.contracts.requests import PingRequest

from ..aggregates.enums import ConnectStatus


class PingHandler(CmdHandlerBase):
    _request: PingRequest
    _client: Client

    def __init__(self, client: Client, request: PingRequest) -> None:
        assert isinstance(request, PingRequest)
        super().__init__(client, request)
        self._is_uploading = False

    def _data_operate(self) -> None:
        info = self._client.info
        listener = self._client.listener
        if info.cookie is None:
            listener.join(self._request.cookie, self._client)
            return
        if info.cookie != self._request.cookie or info.status == ConnectStatus.FINISHED:
            return
        if listener.peer(self._client) is None:
            return
        if info.status == ConnectStatus.WAITING_FOR_ANOTHER:
            info.status = ConnectStatus.CONNECTING
            return
        self.__connecting()

    def __connecting(self):
        assert self._client.info.cookie is not None
        handler = MessageRelayHandler(
            self._client, MessageRelayRequest.gs_parse(self._request.raw_request)
        )
        handler.handle()
        self._client.info.ping_recv_times += 1

        if self._client.info.ping_recv_times >= 7:
            self._client.info.status = ConnectStatus.FINISHED


class MessageRelayHandler(CmdHandlerBase):
    _request: MessageRelayRequest
    _client: Client

    def __init__(self, client: ClientBase, request: RequestBase) -> None:
        super().__init__(client, request)

        self._is_uploading = False

    def _data_operate(self) -> None:
        """
        when we receive udp message, we check whether the client pair is ready.
        if client is ready we send the following data to the another client
        """
        another_client = self._client.listener.peer(self._client)
        if another_client is None:
            return
        from ..contracts.responses import RelayResponse
        from ..contracts.results import RelayResult

        another_client.connection.send(
            RelayResponse.build(RelayResult(self._request.raw_request))
        )
        self._client.log_network_sending(
            f"=> [{another_client.connection.ip_endpoint}] {self._request.raw_request}"
        )
