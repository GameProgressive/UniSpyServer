from frontends.gamespy.protocols.natneg.aggregations.exceptions import EXCEPTIONS
import frontends.gamespy.library.abstractions.handler as lib
from frontends.gamespy.protocols.natneg.abstractions.contracts import (
    RequestBase,
    ResponseBase,
    ResultBase,
)
from frontends.gamespy.protocols.natneg.applications.client import Client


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
