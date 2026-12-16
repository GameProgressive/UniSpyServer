import abc

import core.contracts.base as core
from core.contracts.http_data import HttpData

ClientInfo = core.ClientInfo
RequestBase = core.RequestBase
ResultBase = core.ResultBase


class ResponseBase:
    sending_buffer: bytes | str | HttpData
    _result: ResultBase

    def __init__(self, result: ResultBase) -> None:
        assert issubclass(type(result), ResultBase)
        self._result = result

    @abc.abstractmethod
    def build(self) -> None:
        pass
