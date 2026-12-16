from frontends.gamespy.protocols.web_services.modules.sake.abstractions.handler import (
    CmdHandlerBase,
)
from frontends.gamespy.protocols.web_services.modules.sake.applications.client import (
    Client,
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
from frontends.gamespy.protocols.web_services.modules.sake.contracts.responses import (
    CreateRecordResponse,
    DeleteRecordResponse,
    GetMyRecordsResponse,
    GetRandomRecordsResponse,
    GetRecordCountResponse,
    GetRecordLimitResponse,
    GetSpecificRecordsResponse,
    RateRecordResponse,
    SearchForRecordsResponse,
    UpdateRecordResponse,
)
from frontends.gamespy.protocols.web_services.modules.sake.contracts.results import (
    CreateRecordResult,
    DeleteRecordResult,
    GetMyRecordsResult,
    GetRandomRecordsResult,
    GetRecordCountResult,
    GetRecordLimitResult,
    GetSpecificRecordsResult,
    RateRecordResult,
    SearchForRecordsResult,
    UpdateRecordResult,
)

# General


class CreateRecordHandler(CmdHandlerBase):
    _request: CreateRecordRequest
    _result: CreateRecordResult
    _response: CreateRecordResponse

    def __init__(self, client: Client, request: CreateRecordRequest) -> None:
        assert isinstance(request, CreateRecordRequest)
        super().__init__(client, request)


class GetMyRecordsHandler(CmdHandlerBase):
    _request: GetMyRecordsRequest
    _result: GetMyRecordsResult
    _response: GetMyRecordsResponse

    def __init__(self, client: Client, request: GetMyRecordsRequest) -> None:
        assert isinstance(request, GetMyRecordsRequest)
        super().__init__(client, request)


class SearchForRecordsHandler(CmdHandlerBase):
    _request: SearchForRecordsRequest
    _result: SearchForRecordsResult
    _response: SearchForRecordsResponse

    def __init__(self, client: Client, request: SearchForRecordsRequest) -> None:
        assert isinstance(request, SearchForRecordsRequest)
        super().__init__(client, request)


class DeleteRecordHandler(CmdHandlerBase):
    _request: DeleteRecordRequest
    _result: DeleteRecordResult
    _response: DeleteRecordResponse


class UpdateRecordHandler(CmdHandlerBase):
    _request: UpdateRecordRequest
    _result: UpdateRecordResult
    _response: UpdateRecordResponse


class GetRecordCountHandler(CmdHandlerBase):
    _request: GetRecordCountRequest
    _result: GetRecordCountResult
    _response: GetRecordCountResponse


class GetSpecificRecordsHandler(CmdHandlerBase):
    _request: GetSpecificRecordsRequest
    _result: GetSpecificRecordsResult
    _response: GetSpecificRecordsResponse


class GetRandomRecordsHandler(CmdHandlerBase):
    _request: GetRandomRecordsRequest
    _result: GetRandomRecordsResult
    _response: GetRandomRecordsResponse


class GetRecordLimitHandler(CmdHandlerBase):
    _request: GetRecordLimitRequest
    _result: GetRecordLimitResult
    _response: GetRecordLimitResponse


class RateRecordHandler(CmdHandlerBase):
    _request: RateRecordRequest
    _result: RateRecordResult
    _response: RateRecordResponse
