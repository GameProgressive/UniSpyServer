from datetime import UTC, datetime

from backends.library.abstractions.handler_base import HandlerBase
from core.contracts.gcdkey.results import ExpireResult, PacketResult

from .data import process
from .requests import PacketRequest
from .responses import PacketResponse


class PacketHandler(HandlerBase):
    _request: PacketRequest
    _result: PacketResult
    response: PacketResponse

    def _data_operate(self) -> None:
        assert isinstance(self._request, PacketRequest)
        reply = process(self._session, self._request, datetime.now(UTC))
        self._result = PacketResult(reply=reply)


from .data import expire
from .requests import ExpireRequest
from .responses import ExpireResponse


class ExpireHandler(HandlerBase[ExpireRequest]):
    _request: ExpireRequest
    _result: ExpireResult
    response: ExpireResponse

    def _data_operate(self) -> None:
        self._result = ExpireResult(
            replies=expire(
                self._session, self._request.info.server_id, datetime.now(UTC)
            )
        )
