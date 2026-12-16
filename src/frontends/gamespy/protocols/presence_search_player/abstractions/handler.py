from frontends.gamespy.library.abstractions.handler import CmdHandlerBase as CHB

from ..aggregates.exceptions import (
    EXCEPTIONS,
)
from ..applications.client import (
    Client,
)
from .contracts import (
    RequestBase,
)


class CmdHandlerBase(CHB):
    def __init__(self, client: Client, request: RequestBase) -> None:
        assert issubclass(type(request), RequestBase)
        assert isinstance(client, Client)
        self._exceptions_mapping = EXCEPTIONS
        super().__init__(client, request)
