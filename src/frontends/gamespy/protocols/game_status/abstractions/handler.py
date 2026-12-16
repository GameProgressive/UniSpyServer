import frontends.gamespy.library.abstractions.handler as lib
from core.contracts.game_status.exceptions import EXCEPTIONS
from frontends.gamespy.library.abstractions.contracts import ResponseBase
from frontends.gamespy.protocols.game_status.abstractions.contracts import (
    RequestBase,
    ResultBase,
)
from frontends.gamespy.protocols.game_status.applications.client import Client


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
