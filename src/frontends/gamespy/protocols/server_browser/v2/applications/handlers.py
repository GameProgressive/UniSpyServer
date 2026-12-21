from core.contracts.query_report.game_server_info import GameServerInfo

from ...geolocation import apply_location
from ..abstractions.handler import (
    CmdHandlerBase,
    ServerListUpdateOptionHandlerBase,
)
from ..aggregates.encryption import EnctypeX
from ..aggregates.enums import (
    # RequestType,
    ServerListUpdateOption,
)
from ..contracts.requests import (
    ClientMessageRequest,
    ServerInfoRequest,
    ServerListRequest,
)
from ..contracts.responses import (
    P2PGroupRoomListResponse,
    PushDeleteResponse,
    PushKeysResponse,
    PushServerResponse,
    ServerFullInfoListResponse,
    ServerInfoResponse,
    ServerMainListResponse,
)
from ..contracts.results import (
    PUSH_KEYS,
    P2PGroupRoomListResult,
    PushKeysResult,
    ServerFullInfoListResult,
    ServerInfoResult,
    ServerMainListResult,
)
from .client import Client


def _snapshot(servers: list[GameServerInfo]) -> dict[tuple[str, int], GameServerInfo]:
    return {
        (server.host_ip_address, server.query_report_port): server for server in servers
    }


class ClientMessageHandler(CmdHandlerBase):
    """Submit the destination and untouched binary payload exactly once."""

    _request: ClientMessageRequest


class ServerInfoHandler(CmdHandlerBase):
    _request: ServerInfoRequest
    _result: ServerInfoResult
    _response: ServerInfoResponse

    def __init__(self, client: Client, request: ServerInfoRequest) -> None:
        assert isinstance(request, ServerInfoRequest)
        super().__init__(client, request)


class ServerMainListHandler(ServerListUpdateOptionHandlerBase):
    _request: ServerListRequest
    _result: ServerMainListResult
    _response: ServerMainListResponse

    def __init__(self, client: Client, request: ServerListRequest) -> None:
        assert isinstance(request, ServerListRequest)
        super().__init__(client, request)

    def _data_operate(self):
        super()._data_operate()
        apply_location(self._result.servers_info, projected=True)

    def _response_send(self) -> None:
        if not self._request.update_option & ServerListUpdateOption.PUSH_UPDATES:
            super()._response_send()
            return
        client = self._client
        with client.output_lock:
            if client.closed:
                return
            client.refresh = None
            client.crypto = EnctypeX(
                client.info.game_secret_key, self._request.client_challenge
            )
            client.send(self._response)
            client.send(PushKeysResponse(PushKeysResult(keys=PUSH_KEYS)))
            self._snapshot = _snapshot(self._result.servers_info)
            client.refresh = self.refresh

    def refresh(self) -> None:
        if self._client.closed or self._client.refresh != self.refresh:
            return
        # Reuse the original request and backend filtering, without resetting EnctypeX.
        CmdHandlerBase._data_operate(self)
        apply_location(self._result.servers_info, projected=True)
        current = _snapshot(self._result.servers_info)
        client = self._client
        with client.output_lock:
            if client.closed or client.refresh != self.refresh:
                return
            for key, old in self._snapshot.items():
                if key not in current:
                    client.send(
                        PushDeleteResponse(ServerInfoResult(game_server_info=old))
                    )
            for key, server in current.items():
                old = self._snapshot.get(key)
                if (
                    old is None
                    or old.data != server.data
                    or old.status != server.status
                ):
                    client.send(
                        PushServerResponse(ServerInfoResult(game_server_info=server))
                    )
            self._snapshot = current


class P2PGroupRoomListHandler(ServerListUpdateOptionHandlerBase):
    def _data_operate(self):
        from frontends.gamespy.protocols.server_browser.groups import channels

        super()._data_operate()
        rooms = self._result.peer_room_info
        if rooms:
            self._request.channels = channels(rooms)
            super()._data_operate()

    _request: ServerListRequest
    _result: P2PGroupRoomListResult
    _response: P2PGroupRoomListResponse

    def __init__(self, client: Client, request: ServerListRequest) -> None:
        assert isinstance(request, ServerListRequest)
        super().__init__(client, request)


class ServerFullInfoListHandler(ServerListUpdateOptionHandlerBase):
    """
    In sbctest.c
    line 392 ServerBrowserAuxUpdateServer(sb, server, async, fullUpdate);
    will get the full info of a server such as: player data, server data, team data
    """

    """
    !! below is the source code of sb v2, adhocdata is directly follow the mainlist response
    todo check if adhoc data is append after mainlist response
    if (slist->state == sl_mainlist)
		err = ProcessMainListData(slist);
	if (err != sbe_noerror)
		return err;
	//always need to check this after mainlistdata, in case some extra data has some in (e.g. key list for push)
	if (slist->state == sl_connected && slist->inbufferlen > 0)	
		return ProcessAdHocData(slist);
    """
    _request: ServerListRequest
    _result: ServerFullInfoListResult
    _response: ServerFullInfoListResponse

    def __init__(self, client: Client, request: ServerListRequest) -> None:
        assert isinstance(request, ServerListRequest)
        super().__init__(client, request)

    def _data_operate(self):
        super()._data_operate()
        servers = self._result.servers_info
        apply_location(servers)
        self._result.keys = list(servers[0].data) if servers else []
