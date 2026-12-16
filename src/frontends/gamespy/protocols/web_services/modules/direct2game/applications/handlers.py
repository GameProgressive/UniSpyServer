from frontends.gamespy.protocols.web_services.modules.direct2game.abstractions.handler import (
    CmdHandlerBase,
)
from frontends.gamespy.protocols.web_services.modules.direct2game.applications.client import (
    Client,
)
from frontends.gamespy.protocols.web_services.modules.direct2game.contracts.requests import (
    GetPurchaseHistoryRequest,
    GetStoreAvailabilityRequest,
)
from frontends.gamespy.protocols.web_services.modules.direct2game.contracts.responses import (
    GetPurchaseHistoryResponse,
    GetStoreAvailabilityResponse,
)
from frontends.gamespy.protocols.web_services.modules.direct2game.contracts.results import (
    GetPurchaseHistoryResult,
    GetStoreAvailabilityResult,
)


class GetPurchaseHistoryHandler(CmdHandlerBase):
    _request: GetPurchaseHistoryRequest
    _result: GetPurchaseHistoryResult
    _response: GetPurchaseHistoryResponse

    def __init__(self, client: Client, request: GetPurchaseHistoryRequest) -> None:
        assert isinstance(request, GetPurchaseHistoryRequest)
        super().__init__(client, request)


class GetStoreAvailabilityHandler(CmdHandlerBase):
    _request: GetStoreAvailabilityRequest
    _result: GetStoreAvailabilityResult
    _response: GetStoreAvailabilityResponse

    def __init__(self, client: Client, request: GetStoreAvailabilityRequest) -> None:
        assert isinstance(request, GetStoreAvailabilityRequest)
        super().__init__(client, request)
