from sqlalchemy.orm import Session

import core.contracts.base as core
import core.contracts.relay as fnt
from backends.library.abstractions.handler_base import HandlerBase
from core.contracts.relay import AllocationResult

from .data import post_allocation
from .requests import AllocateRequest
from .responses import AllocationResponse


class AllocateHandler(HandlerBase[AllocateRequest]):
    _request: AllocateRequest
    _result: AllocationResult
    response: AllocationResponse

    def _request_check(self) -> None:
        self._request.check()

    def _data_operate(self) -> None:
        self._result = AllocationResult(address=post_allocation(self._request.data))


def allocate(
    info: core.ClientInfo, request: fnt.CreateRelay, session: Session | None = None
) -> tuple[int, str, int] | None:
    handler = AllocateHandler(AllocateRequest(info=info, data=request))
    if session is None:
        handler.handle()
    else:
        handler.handle_in_session(session)
    return handler.response.result.address
