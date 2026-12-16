from frontends.gamespy.library.abstractions.handler import CmdHandlerBase
from frontends.gamespy.library.abstractions.switcher import SwitcherBase
from frontends.gamespy.library.extentions.string_extentions import get_kv_str_name

from ..aggregates.enums import CommandName
from ..aggregates.exceptions import (
    QRException,
)
from ..contracts.requests import (
    HeartbeatPreRequest,
    LegacyHeartbeatRequest,
)
from .client import Client
from .handlers import (
    HeartbeatPreHandler,
    LegacyHeartbeatHandler,
)


class Switcher(SwitcherBase):
    _raw_request: str
    _client: Client

    def _process_raw_request(self) -> None:
        if len(self._raw_request) < 4:
            raise QRException("Invalid request length")
        if self._raw_request[0] != "\\":
            raise QRException("Invalid queryreport v1 request")
        name = get_kv_str_name(self._raw_request)
        if name not in CommandName:
            self._client.log_debug(f"Request: {name} is not a valid request.")
        self._requests.append((CommandName(name), self._raw_request))

    def _create_cmd_handlers(
        self, name: CommandName, raw_request: str
    ) -> CmdHandlerBase | None:
        match name:
            case CommandName.HEARTBEAT:
                return HeartbeatPreHandler(
                    self._client, HeartbeatPreRequest.gs_parse(raw_request)
                )
            case CommandName.HEARTBEAT_ACK:
                return LegacyHeartbeatHandler(
                    self._client, LegacyHeartbeatRequest.gs_parse(raw_request)
                )
