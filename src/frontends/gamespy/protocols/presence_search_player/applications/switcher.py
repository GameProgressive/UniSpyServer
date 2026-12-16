from frontends.gamespy.library.abstractions.switcher import SwitcherBase
from frontends.gamespy.library.extentions.string_extentions import (
    get_kv_str_name,
    split_nested_kv_str,
)

from ..abstractions.handler import (
    CmdHandlerBase,
)
from ..aggregates.enums import (
    CommandName,
)
from ..contracts.requests import (
    CheckRequest,
    PMatchRequest,
    ProfileListRequest,
    NewUserRequest,
    NicksRequest,
    OthersListRequest,
    OthersRequest,
    SearchRequest,
    SearchUniqueRequest,
    UniqueSearchRequest,
    ValidRequest,
)
from .directory import PMatchHandler, ProfileListHandler
from .client import (
    Client,
)
from .handlers import (
    CheckHandler,
    NewUserHandler,
    NicksHandler,
    OthersHandler,
    OthersListHandler,
    SearchHandler,
    SearchUniqueHandler,
    UniqueSearchHandler,
    ValidHandler,
)


class Switcher(SwitcherBase):
    _raw_request: str
    _client: Client

    def __init__(self, client: Client, raw_request: str):
        assert isinstance(client, Client)
        assert isinstance(raw_request, str)
        super().__init__(client, raw_request)

    def _process_raw_request(self):
        if self._raw_request[0] != "\\":
            self._client.log_info("Invalid request received!")
            return
        raw_requests = split_nested_kv_str(self._raw_request)
        for raw_request in raw_requests:
            name = get_kv_str_name(raw_request)
            if name not in CommandName:
                self._client.log_debug(f"Request: {name} is not a valid request.")
                continue
            self._requests.append((CommandName(name), raw_request))

    def _create_cmd_handlers(
        self, name: object, raw_request: object
    ) -> CmdHandlerBase | None:
        assert isinstance(name, CommandName)
        assert isinstance(raw_request, str)
        match name:
            case CommandName.CHECK:
                return CheckHandler(self._client, CheckRequest.gs_parse(raw_request))
            case CommandName.NEWUSER:
                return NewUserHandler(
                    self._client, NewUserRequest.gs_parse(raw_request)
                )
            case CommandName.NICKS:
                return NicksHandler(self._client, NicksRequest.gs_parse(raw_request))
            case CommandName.OTHERS:
                return OthersHandler(self._client, OthersRequest.gs_parse(raw_request))
            case CommandName.OTHERSLIST:
                return OthersListHandler(
                    self._client, OthersListRequest.gs_parse(raw_request)
                )
            case CommandName.PMATCH:
                return PMatchHandler(self._client, PMatchRequest.gs_parse(raw_request))
            case CommandName.PROFILELIST:
                return ProfileListHandler(
                    self._client, ProfileListRequest.gs_parse(raw_request)
                )
            case CommandName.SEARCH:
                return SearchHandler(self._client, SearchRequest.gs_parse(raw_request))
            case CommandName.SEARCHUNIQUE:
                return SearchUniqueHandler(
                    self._client, SearchUniqueRequest.gs_parse(raw_request)
                )
            case CommandName.UNIQUESearch:
                return UniqueSearchHandler(
                    self._client, UniqueSearchRequest.gs_parse(raw_request)
                )
            case CommandName.VALID:
                return ValidHandler(self._client, ValidRequest.gs_parse(raw_request))
            case _:
                return None
