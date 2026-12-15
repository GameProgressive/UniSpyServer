from typing import TYPE_CHECKING, cast
from uuid import UUID

from backends.library.abstractions.contracts import OKResponse
import backends.protocols.gamespy.query_report.data as data
from backends.library.abstractions.handler_base import HandlerBase
from backends.protocols.gamespy.query_report.broker import get_broker
from backends.protocols.gamespy.query_report.requests import ClientMessageRequest
from backends.protocols.gamespy.server_browser.v2.requests import (
    AdHocRequestBase,
    ClientMessageRequest,
    ServerInfoRequest,
    ServerListRequest,
)
from backends.protocols.gamespy.server_browser.v2.responses import (
    P2PGroupRoomListResponse,
    ServerFullInfoListResponse,
    ServerInfoResponse,
    ServerMainListResponse,
)
from frontends.gamespy.protocols.query_report.aggregates.game_server_info import (
    GameServerInfo,
)
from frontends.gamespy.protocols.query_report.aggregates.peer_room_info import (
    PeerRoomInfo,
)
from frontends.gamespy.protocols.query_report.v2.aggregates.enums import CommndName
from frontends.gamespy.protocols.server_browser.v2.aggregations.enums import (
    GameServerFlags,
)
from frontends.gamespy.protocols.server_browser.v2.aggregations.exceptions import (
    SBException,
)
from frontends.gamespy.protocols.server_browser.v2.contracts.results import (
    P2PGroupRoomListResult,
    ClientMessage,
    ServerFullInfoListResult,
    ServerMainListResult,
    ServerInfoResult,
)

# region Server list


class P2PGroupRoomListHandler(HandlerBase):
    _request: ServerListRequest
    _caches: list[PeerRoomInfo]
    response: P2PGroupRoomListResponse

    def __init__(self, request: ServerListRequest) -> None:
        assert isinstance(request, ServerListRequest)
        super().__init__(request)

    def _data_operate(self):
        self._secret_key = data.get_secret_key(
            self._request.data.game_name, self._session
        )
        self._caches = data.get_peer_group_channel(
            self._request.data.game_name, self._session
        )

    def _result_construct(self) -> None:
        assert isinstance(self._caches, list) and all(
            isinstance(item, PeerRoomInfo) for item in self._caches
        )

        self._result = P2PGroupRoomListResult(
            client_remote_ip=self._request.info.client_ip,
            flag=GameServerFlags.HAS_KEYS_FLAG,
            game_secret_key=self._secret_key,
            peer_room_info=self._caches,
            keys=self._request.data.keys,
        )


class ServerMainListHandler(HandlerBase):
    _request: ServerListRequest
    _caches: list[GameServerInfo]
    _secret_key: str
    response: ServerMainListResponse

    def _data_operate(self):
        self._secret_key = data.get_secret_key(
            self._request.data.game_name, self._session
        )
        self._caches = data.get_server_info_list_with_game_name(
            self._request.data.game_name, self._session
        )
        if self._request.data.max_servers is not None:
            self._caches = self._caches[:self._request.data.max_servers]
        # we just need server data
        for cache in self._caches:
            filtered_data = {}
            for key in self._request.data.keys:
                if key in cache.data:
                    filtered_data[key] = cache.data[key]
            cache.data = filtered_data

    def _result_construct(self):
        assert isinstance(self._caches, list) and all(
            isinstance(item, GameServerInfo) for item in self._caches
        )

        if TYPE_CHECKING:
            self._caches = cast(list[GameServerInfo], self._caches)
        self._result = ServerMainListResult(
            client_remote_ip=self._request.info.client_ip,
            game_secret_key=self._secret_key,
            servers_info=self._caches,
            keys=self._request.data.keys,
        )


class ServerFullInfoListHandler(HandlerBase):
    _request: ServerListRequest
    _caches: list[GameServerInfo]
    response: ServerFullInfoListResponse

    def _data_operate(self):
        self._secret_key = data.get_secret_key(
            self._request.data.game_name, self._session
        )
        self._caches = data.get_server_info_list_with_game_name(
            self._request.data.game_name, self._session
        )

    def _result_construct(self):
        assert isinstance(self._caches, list) and all(
            isinstance(item, GameServerInfo) for item in self._caches
        )
        if TYPE_CHECKING:
            self._caches = cast(list[GameServerInfo], self._caches)
        all_keys = list(self._caches[0].data) if self._caches else []
        self._result = ServerFullInfoListResult(
            client_remote_ip=self._request.info.client_ip,
            game_secret_key=self._secret_key,
            servers_info=self._caches,
            keys=all_keys,
        )


# region Adhoc


class AdHocHandler(HandlerBase):
    _request: AdHocRequestBase

    def _data_operate(self):
        raise NotImplementedError()


class ClientMessageHandler(HandlerBase):
    """
    client -> server browser -> backend -> sb-SendMessageHandler -> qr-ClientMessageHandler -> websocket -> query report -> client
    """

    _request: ClientMessageRequest
    response: OKResponse

    def _data_operate(self):
        # construct client message and invoke frontends qr server client message
        cache = data.get_game_server_cache_by_ip_port(
            self._request.data.game_server_ip,
            self._request.data.game_server_port,
            self._session,
        )
        if cache is None:
            raise SBException(
                f"could not find game server: {self._request.data.game_server_ip}:{self._request.data.game_server_port}"
            )
        assert isinstance(cache.instant_key, str)
        assert isinstance(cache.server_id, UUID)
        import frontends.gamespy.protocols.query_report.v2.contracts.requests as qr_v2_fnt
        import backends.protocols.gamespy.query_report.requests as qr_v2
        qr_request = qr_v2.ClientMessageRequest(
            info=self._request.info,
            data=qr_v2_fnt.ClientMessageRequest.model_validate(
                self._request.data.model_dump()
            ),
        )

        get_broker().publish_message(qr_request.model_dump_json())


class ServerInfoHandler(HandlerBase):
    _request: ServerInfoRequest
    response: ServerInfoResponse

    def __init__(self, request: ServerInfoRequest) -> None:
        assert isinstance(request, ServerInfoRequest)
        super().__init__(request)

    def _data_operate(self) -> None:
        self._data = data.get_server_info_with_ip_and_port(
            self._request.data.game_server_public_ip,
            self._request.data.game_server_public_port,
            self._session,
        )

    def _result_construct(self) -> None:
        # TODO: check whether we need response when gameserver not exist
        if self._data is None:
            return
        self._result = ServerInfoResult(game_server_info=self._data)
