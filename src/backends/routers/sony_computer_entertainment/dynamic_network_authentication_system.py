from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rest import limited_route
from backends.protocols.sony_computer_entertainment.dynamic_network_authentication_system.handlers import (
    DNASHandler,
)
from backends.protocols.sony_computer_entertainment.dynamic_network_authentication_system.requests import (
    DNASRequest,
)
from backends.protocols.sony_computer_entertainment.dynamic_network_authentication_system.responses import (
    DNASResponse,
)
from backends.urls import SCE_DNAS
from core.contracts.listeners import ENDPOINTS

router = APIRouter(
    tags=["SCE DNAS"],
    route_class=limited_route(max(ENDPOINTS[n].limit for n in ["DNAS"])),
)


@router.post(f"{SCE_DNAS}/HttpHandler", responses=RESPONSES_DEF)
def process(request: DNASRequest) -> DNASResponse:
    handler = DNASHandler(request)
    handler.handle()
    return handler.response
