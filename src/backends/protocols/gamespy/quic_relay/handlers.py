import core.contracts.relay_requests as fnt
from backends.library.abstractions.handler_base import HandlerBase
from backends.services.relay.leases import execute

from .data import authorize
from .requests import AuthorizeRequest, LeaseRequest
from .responses import AuthorizeResponse, LeaseResponse


class AuthorizeHandler(HandlerBase[AuthorizeRequest]):
    _request: AuthorizeRequest
    _result: fnt.PathResult
    response: AuthorizeResponse

    def _data_operate(self) -> None:
        self._result = fnt.PathResult(grant=authorize(self._request.data))


class LeaseHandler(HandlerBase[LeaseRequest]):
    _request: LeaseRequest
    _result: fnt.LeaseResult
    response: LeaseResponse

    def _data_operate(self) -> None:
        self._result = execute(
            self._request.info.server_id, self._request.data, self._session
        )
