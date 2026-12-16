from frontends.gamespy.library.abstractions.handler import CmdHandlerBase as CHB

from ..applications.client import Client
from .contracts import (
    RequestBase,
)


class CmdHandlerBase(CHB):
    def __init__(self, client: Client, request: RequestBase) -> None:
        assert issubclass(type(request), RequestBase)
        assert isinstance(client, Client)
        super().__init__(client, request)
