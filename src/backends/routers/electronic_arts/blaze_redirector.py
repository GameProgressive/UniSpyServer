from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rest import limited_route
from backends.protocols.electronic_arts.blaze_redirector.handlers import (
    BlazeRedirectorHandler,
)
from backends.protocols.electronic_arts.blaze_redirector.requests import (
    BlazeRedirectorRequest,
)
from backends.protocols.electronic_arts.blaze_redirector.responses import (
    BlazeRedirectorResponse,
)
from backends.urls import EA_BLAZE
from core.contracts.listeners import ENDPOINTS

router = APIRouter(
    tags=["EA BlazeRedirector"],
    route_class=limited_route(max(ENDPOINTS[n].limit for n in ["BlazeRedirector"])),
)


@router.post(f"{EA_BLAZE}/GetServerInstanceHandler", responses=RESPONSES_DEF)
def process(request: BlazeRedirectorRequest) -> BlazeRedirectorResponse:
    handler = BlazeRedirectorHandler(request)
    handler.handle()
    return handler.response
