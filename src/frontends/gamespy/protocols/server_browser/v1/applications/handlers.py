from ..abstractions.handler import (
    HandlerBase,
)
from ..contracts.requests import (
    ServerListRequest,
)
from ..contracts.responses import (
    GroupListResponse,
    ServerInfoResponse,
    ServerListCompressResponse,
)
from ..contracts.results import (
    GroupListResult,
    ServerInfoResult,
    ServerListCompressResult,
)


class ServerInfoHandler(HandlerBase):
    _request: ServerListRequest
    _result: ServerInfoResult
    _response: ServerInfoResponse


class ServerListCompressHandler(HandlerBase):
    _request: ServerListRequest
    _result: ServerListCompressResult
    _response: ServerListCompressResponse


class GroupListHandler(HandlerBase):
    def _data_operate(self):
        from frontends.gamespy.protocols.server_browser.groups import channels

        super()._data_operate()
        rooms = self._result.peer_rooms
        if rooms:
            self._request.channels = channels(rooms)
            super()._data_operate()

    _request: ServerListRequest
    _result: GroupListResult
    _response: GroupListResponse
