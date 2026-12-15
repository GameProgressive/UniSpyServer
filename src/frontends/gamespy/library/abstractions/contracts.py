import abc

import core.contracts.base as shared
from core.contracts.base import ClientInfo as ClientInfo
from core.contracts.base import ResultBase as ResultBase
from frontends.gamespy.library.network.http_data import HttpData


class RequestBase(shared.RequestBase):
    @staticmethod
    def gs_parse(raw_request: bytes | str | HttpData) -> "RequestBase":
        data = RequestBase(raw_request=raw_request, command_name=None)
        return data


class ResponseBase:
    sending_buffer: bytes | str | HttpData
    _result: ResultBase

    def __init__(self, result: ResultBase) -> None:
        assert issubclass(type(result), ResultBase)
        self._result = result

    @abc.abstractmethod
    def build(self) -> None:
        pass
