from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rpc import protected_route
from backends.protocols.ea.cnc.handlers import CNCOnlineHandler
from backends.protocols.ea.cnc.requests import CNCOnlineRequest
from backends.protocols.ea.cnc.responses import CNCOnlineResponse
from backends.urls import EA_CNC
from core.contracts.listeners import ENDPOINTS, rpc_token

router = APIRouter(
    tags=["EA CNCOnline"],
    route_class=protected_route(
        rpc_token, max(ENDPOINTS[n].limit for n in ["CNCOnline", "CNCLadder"])
    ),
)


@router.post(f"{EA_CNC}/HttpHandler", responses=RESPONSES_DEF)
def process(request: CNCOnlineRequest) -> CNCOnlineResponse:
    handler = CNCOnlineHandler(request)
    handler.handle()
    return handler.response
