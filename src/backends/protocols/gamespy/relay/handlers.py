import core.contracts.gamespy.relay.requests as fnt
from backends.library.abstractions.handler_base import HandlerBase

from .data import authorize
from .requests import AuthorizeRequest
from .responses import AuthorizeResponse


class AuthorizeHandler(HandlerBase[AuthorizeRequest]):
    _request: AuthorizeRequest
    _result: fnt.PathResult
    response: AuthorizeResponse

    def _data_operate(self) -> None:
        self._result = fnt.PathResult(grant=authorize(self._request.data))
