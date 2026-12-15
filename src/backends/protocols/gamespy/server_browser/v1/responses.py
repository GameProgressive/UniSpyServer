from backends.library.abstractions.contracts import DataResponse
from core.contracts.server_browser.v1.results import (
    GroupListResult,
    ServerInfoResult,
    ServerListCompressResult,
)


class ServerInfoResponse(DataResponse):
    result: ServerInfoResult


class ServerListCompressResponse(DataResponse):
    result: ServerListCompressResult


class GroupListResponse(DataResponse):
    result: GroupListResult
