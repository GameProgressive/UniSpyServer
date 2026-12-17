from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rest import limited_route
from backends.protocols.electronic_arts.command_and_conquer.handlers import (
    CNCOnlineHandler,
)
from backends.protocols.electronic_arts.command_and_conquer.requests import (
    CNCOnlineRequest,
)
from backends.protocols.electronic_arts.command_and_conquer.responses import (
    CNCOnlineResponse,
)
from backends.urls import EA_CNC
from core.contracts.listeners import ENDPOINTS

router = APIRouter(
    tags=["EA CNCOnline"],
    route_class=limited_route(
        max(ENDPOINTS[n].limit for n in ["CNCOnline", "CNCLadder"])
    ),
)


@router.post(f"{EA_CNC}/HttpHandler", responses=RESPONSES_DEF)
def process(request: CNCOnlineRequest) -> CNCOnlineResponse:
    handler = CNCOnlineHandler(request)
    handler.handle()
    return handler.response
