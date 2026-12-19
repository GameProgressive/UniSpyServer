from sqlalchemy.orm import Session

import core.contracts.base as core
import core.contracts.relay as fnt
from backends.library.abstractions.handler_base import HandlerBase
from core.contracts.relay import AllocationResult
from core.contracts.relay_requests import LeaseResult, PathResult

from .authorization import authorize
from .data import post_allocation
from .leases import execute
from .requests import AllocateRequest, AuthorizeRequest, LeaseRequest
from .responses import AllocationResponse, AuthorizeResponse, LeaseResponse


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


class LeaseHandler(HandlerBase[LeaseRequest]):
    _request: LeaseRequest
    _result: LeaseResult
    response: LeaseResponse

    def _data_operate(self) -> None:
        self._result = execute(
            self._request.info.server_id, self._request.data, self._session
        )


class AuthorizeHandler(HandlerBase[AuthorizeRequest]):
    _request: AuthorizeRequest
    _result: PathResult
    response: AuthorizeResponse

    def _data_operate(self) -> None:
        self._result = PathResult(grant=authorize(self._request.data))
