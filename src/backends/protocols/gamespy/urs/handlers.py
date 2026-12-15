from sqlalchemy.orm import Session

from backends.library.abstractions.handler_base import HandlerBase
from core.contracts.urs import CreateRelay

from .data import post_allocation
from .requests import AllocateRequest
from .responses import AllocationResponse, AllocationResult


class AllocateHandler(HandlerBase[AllocateRequest]):
    _request: AllocateRequest
    _result: AllocationResult
    response: AllocationResponse

    def _request_check(self) -> None:
        self._request.check()

    def _data_operate(self) -> None:
        self._result = AllocationResult(address=post_allocation(self._request))


def allocate(
    request: CreateRelay, session: Session | None = None
) -> tuple[int, str, int] | None:
    handler = AllocateHandler(AllocateRequest.model_validate(request.model_dump()))
    if session is None:
        handler.handle()
    else:
        handler.handle_in_session(session)
    return handler.response.result.address
