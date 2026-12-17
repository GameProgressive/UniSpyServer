from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rest import limited_route
from backends.protocols.activision.tony_hawk.handlers import TonyHawkHandler
from backends.protocols.activision.tony_hawk.requests import TonyHawkRequest
from backends.protocols.activision.tony_hawk.responses import TonyHawkResponse
from backends.urls import ACTIVISION_TH
from core.contracts.listeners import ENDPOINTS

router = APIRouter(
    tags=["Activision TonyHawk"],
    route_class=limited_route(max(ENDPOINTS[n].limit for n in ["TonyHawk"])),
)


@router.post(f"{ACTIVISION_TH}/HttpHandler", responses=RESPONSES_DEF)
def process(request: TonyHawkRequest) -> TonyHawkResponse:
    handler = TonyHawkHandler(request)
    handler.handle()
    return handler.response
