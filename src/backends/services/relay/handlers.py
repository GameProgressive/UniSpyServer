from backends.library.abstractions.handler_base import HandlerBase

from core.contracts.relay_requests import LeaseResult, PathResult

from .authorization import authorize
from .leases import execute
from .requests import AuthorizeRequest, LeaseRequest
from .responses import AuthorizeResponse, LeaseResponse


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
