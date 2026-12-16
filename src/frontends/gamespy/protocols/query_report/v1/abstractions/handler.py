import frontends.gamespy.library.abstractions.handler as lib

from ..applications.client import Client
from .contracts import (
    RequestBase,
)


class CmdHandlerBase(lib.CmdHandlerBase):
    def __init__(self, client: Client, request: RequestBase) -> None:
        assert issubclass(type(request), RequestBase)
        assert isinstance(client, Client)
        super().__init__(client, request)
