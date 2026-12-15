from frontends.gamespy.library.abstractions.handler import CmdHandlerBase as CHB
from frontends.gamespy.protocols.presence_search_player.abstractions.contracts import (
    RequestBase,
)
from frontends.gamespy.protocols.presence_search_player.aggregates.exceptions import (
    EXCEPTIONS,
)
from frontends.gamespy.protocols.presence_search_player.applications.client import (
    Client,
)


class CmdHandlerBase(CHB):
    def __init__(self, client: Client, request: RequestBase) -> None:
        assert issubclass(type(request), RequestBase)
        assert isinstance(client, Client)
        self._exceptions_mapping = EXCEPTIONS
        super().__init__(client, request)
