from frontends.gamespy.library.abstractions.switcher import SwitcherBase
from frontends.gamespy.library.exceptions.general import UniSpyException
from frontends.gamespy.protocols.natneg.aggregates.enums import CommandName
from frontends.gamespy.protocols.natneg.contracts.requests import PingRequest

from ..abstractions.handler import (
    CmdHandlerBase,
)
from ..contracts.requests import (
    MessageRelayRequest,
)
from .client import Client
from .handlers import (
    MessageRelayHandler,
    PingHandler,
)


class Switcher(SwitcherBase):
    _raw_request: bytes
    _client: Client

    def __init__(self, client: Client, raw_request: bytes) -> None:
        super().__init__(client, raw_request)
        assert issubclass(type(client), Client)
        assert isinstance(raw_request, bytes)

    def _process_raw_request(self) -> None:
        from frontends.gamespy.protocols.natneg.abstractions.contracts import MAGIC_DATA

        if (
            len(self._raw_request) >= 20
            and self._raw_request.startswith(bytes(MAGIC_DATA))
            and self._raw_request[7] == CommandName.PING.value
        ):
            self._requests.append((CommandName.PING, self._raw_request))
        else:
            self._requests.append((CommandName.RELAY_MSG, self._raw_request))

    def _create_cmd_handlers(self, name: object, raw_request: object) -> CmdHandlerBase:
        assert isinstance(name, CommandName)
        assert isinstance(raw_request, bytes)
        client = self._client
        match name:
            case CommandName.PING:
                return PingHandler(client, PingRequest.gs_parse(raw_request))
            case CommandName.RELAY_MSG:
                return MessageRelayHandler(
                    client, MessageRelayRequest.gs_parse(raw_request)
                )
            case _:
                raise UniSpyException("unable to handle the message")
