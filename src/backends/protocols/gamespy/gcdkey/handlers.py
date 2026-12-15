from datetime import UTC, datetime

from backends.library.abstractions.handler_base import HandlerBase
from backends.protocols.gamespy.gcdkey.data import process
from backends.protocols.gamespy.gcdkey.requests import PacketRequest
from core.contracts.gcdkey.results import PacketResult

from .responses import PacketResponse


class PacketHandler(HandlerBase):
    response: PacketResponse

    def _data_operate(self) -> None:
        assert isinstance(self._request, PacketRequest)
        reply = process(self._session, self._request, datetime.now(UTC))
        self._result = PacketResult(reply=reply)


from .data import expire
from .requests import ExpireRequest
from .responses import ExpireResponse, ExpireResult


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
