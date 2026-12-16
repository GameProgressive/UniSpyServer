import frontends.gamespy.protocols.web_services.applications.switcher as web
from frontends.gamespy.library.abstractions.handler import CmdHandlerBase
from frontends.gamespy.library.network.http_data import HttpData
from frontends.gamespy.protocols.web_services.applications.handlers import (
    SubmissionHandler,
)
from frontends.gamespy.protocols.web_services.contracts.requests import (
    SubmissionRequest,
)
from frontends.gamespy.protocols.web_services.modules.sake.aggregates.enums import (
    CommandName,
    SakeCode,
)
from frontends.gamespy.protocols.web_services.modules.sake.aggregates.exceptions import (
    SakeException,
)
from frontends.gamespy.protocols.web_services.modules.sake.applications.handlers import (
    CreateRecordHandler,
    DeleteRecordHandler,
    GetMyRecordsHandler,
    GetRandomRecordsHandler,
    GetRecordCountHandler,
    GetRecordLimitHandler,
    GetSpecificRecordsHandler,
    RateRecordHandler,
    SearchForRecordsHandler,
    UpdateRecordHandler,
)
from frontends.gamespy.protocols.web_services.modules.sake.contracts.requests import (
    CreateRecordRequest,
    DeleteRecordRequest,
    GetMyRecordsRequest,
    GetRandomRecordsRequest,
    GetRecordCountRequest,
    GetRecordLimitRequest,
    GetSpecificRecordsRequest,
    RateRecordRequest,
    SearchForRecordsRequest,
    UpdateRecordRequest,
)


class Switcher(web.Switcher):
    _raw_request: HttpData

    def _create_cmd_handlers(
        self, name: str, raw_request: HttpData
    ) -> CmdHandlerBase | None:
        if name == "ExecuteAdapter":
            return SubmissionHandler(
                self._client, SubmissionRequest.gs_parse(raw_request)
            )
        cmd = CommandName("GetRandomRecords" if name == "GetRandomRecord" else name)
        try:
            return self._dispatch(cmd, raw_request)
        except (KeyError, IndexError, TypeError, ValueError, OverflowError) as exc:
            raise SakeException(SakeCode.FIELD_TYPE_INVALID.value, cmd) from exc

    def _dispatch(
        self, cmd: CommandName, raw_request: HttpData
    ) -> CmdHandlerBase | None:
        match cmd:
            case CommandName.GET_SPECIFIC_RECORD:
                return GetSpecificRecordsHandler(
                    self._client, GetSpecificRecordsRequest.gs_parse(raw_request)
                )
            case CommandName.CREATE_RECORD:
                return CreateRecordHandler(
                    self._client, CreateRecordRequest.gs_parse(raw_request)
                )
            case CommandName.DELETE_RECORD:
                return DeleteRecordHandler(
                    self._client, DeleteRecordRequest.gs_parse(raw_request)
                )
            case CommandName.GET_RECORD_COUNT:
                return GetRecordCountHandler(
                    self._client, GetRecordCountRequest.gs_parse(raw_request)
                )
            case CommandName.GET_MY_RECORD:
                return GetMyRecordsHandler(
                    self._client, GetMyRecordsRequest.gs_parse(raw_request)
                )
            case CommandName.GET_RANDOM_RECORD:
                return GetRandomRecordsHandler(
                    self._client, GetRandomRecordsRequest.gs_parse(raw_request)
                )
            case CommandName.GET_RECORD_LIMIT:
                return GetRecordLimitHandler(
                    self._client, GetRecordLimitRequest.gs_parse(raw_request)
                )
            case CommandName.RATE_RECORD:
                return RateRecordHandler(
                    self._client, RateRecordRequest.gs_parse(raw_request)
                )
            case CommandName.SEARCH_FOR_RECORD:
                return SearchForRecordsHandler(
                    self._client, SearchForRecordsRequest.gs_parse(raw_request)
                )
            case CommandName.UPDATE_RECORD:
                return UpdateRecordHandler(
                    self._client, UpdateRecordRequest.gs_parse(raw_request)
                )
            case _:
                self._client.log_error(f"Unknown {cmd.value} request received")
                return None
