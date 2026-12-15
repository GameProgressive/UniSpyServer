from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rpc import protected_route
from backends.protocols.activision.th.handlers import TonyHawkHandler
from backends.protocols.activision.th.requests import TonyHawkRequest
from backends.protocols.activision.th.responses import TonyHawkResponse
from backends.urls import ACTIVISION_TH
from core.contracts.listeners import ENDPOINTS, rpc_token

router = APIRouter(
    tags=["Activision TonyHawk"],
    route_class=protected_route(
        rpc_token, max(ENDPOINTS[n].limit for n in ["TonyHawk"])
    ),
)


@router.post(f"{ACTIVISION_TH}/HttpHandler", responses=RESPONSES_DEF)
def process(request: TonyHawkRequest) -> TonyHawkResponse:
    handler = TonyHawkHandler(request)
    handler.handle()
    return handler.response
