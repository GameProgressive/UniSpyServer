import core.contracts.base as core
from frontends.gamespy.library.network.http_data import HttpData
from frontends.library.abstractions.contracts import ResponseBase as ResponseBase

ClientInfo = core.ClientInfo
ResultBase = core.ResultBase


class RequestBase(core.RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "RequestBase":
        data = RequestBase(raw_request=raw_request, command_name=None)
        return data
