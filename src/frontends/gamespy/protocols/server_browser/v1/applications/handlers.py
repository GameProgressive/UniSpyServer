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
    _request: ServerListRequest
    _result: GroupListResult
    _response: GroupListResponse
