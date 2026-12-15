import abc

from core.contracts.base import ClientInfo as ClientInfo
from core.contracts.base import RequestBase as RequestBase
from core.contracts.base import ResultBase as ResultBase
from core.contracts.http_data import HttpData


class ResponseBase:
    sending_buffer: bytes | str | HttpData
    _result: ResultBase

    def __init__(self, result: ResultBase) -> None:
        assert issubclass(type(result), ResultBase)
        self._result = result

    @abc.abstractmethod
    def build(self) -> None:
        pass
