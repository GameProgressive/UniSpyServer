import frontends.gamespy.library.abstractions.handler as lib

from ..aggregates.exceptions import EXCEPTIONS
from ..applications.client import Client
from .contracts import (
    RequestBase,
    ResponseBase,
    ResultBase,
)


class CmdHandlerBase(lib.CmdHandlerBase):
    _exceptions_mapping = EXCEPTIONS
    _request: RequestBase
    _result: ResultBase
    _response: ResponseBase

    def __init__(self, client: Client, request: RequestBase) -> None:
        super().__init__(client, request)
        assert isinstance(client, Client)
        assert issubclass(type(request), RequestBase)


if __name__ == "__main__":
    # cmd = CmdHandlerBase(None, None)
    pass
