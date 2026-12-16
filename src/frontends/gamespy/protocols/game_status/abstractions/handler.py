import frontends.gamespy.library.abstractions.handler as lib
from core.contracts.game_status.exceptions import EXCEPTIONS
from frontends.gamespy.library.abstractions.contracts import ResponseBase

from ..applications.client import Client
from .contracts import (
    RequestBase,
    ResultBase,
)


class CmdHandlerBase(lib.CmdHandlerBase):
    _exceptions_mapping = EXCEPTIONS
    _client: Client
    _request: RequestBase
    _result: ResultBase
    _response: ResponseBase | None

    def __init__(self, client: Client, request: RequestBase) -> None:
        super().__init__(client, request)
        assert isinstance(client, Client)
        assert issubclass(type(request), RequestBase)
