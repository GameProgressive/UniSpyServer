import core.contracts.base as shared
from core.contracts.base import ClientInfo as ClientInfo
from core.contracts.base import ResultBase as ResultBase
from frontends.gamespy.library.network.http_data import HttpData
from frontends.library.abstractions.contracts import ResponseBase as ResponseBase


class RequestBase(shared.RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "RequestBase":
        data = RequestBase(raw_request=raw_request, command_name=None)
        return data
