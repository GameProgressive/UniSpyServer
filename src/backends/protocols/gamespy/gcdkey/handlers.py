from datetime import UTC, datetime

from backends.library.abstractions.contracts import DataResponse
from backends.library.abstractions.handler_base import HandlerBase
from backends.protocols.gamespy.gcdkey.data import process
from backends.protocols.gamespy.gcdkey.requests import PacketRequest
from core.contracts.gcdkey.results import PacketResult


class PacketResponse(DataResponse):
    result: PacketResult


class PacketHandler(HandlerBase):
    response: PacketResponse

    def _data_operate(self) -> None:
        assert isinstance(self._request, PacketRequest)
        reply = process(self._session, self._request, datetime.now(UTC))
        self._result = PacketResult(reply=reply)
