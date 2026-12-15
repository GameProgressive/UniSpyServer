from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rpc import protected_route
from backends.protocols.gamespy.bfmc.handlers import BFMCHandler
from backends.protocols.gamespy.bfmc.requests import BFMCRequest
from backends.protocols.gamespy.bfmc.responses import BFMCResponse
from backends.urls import GAMESPY_BFMC
from core.contracts.listeners import ENDPOINTS, rpc_token

router = APIRouter(
    tags=["GameSpy BFMC"],
    route_class=protected_route(rpc_token, max(ENDPOINTS[n].limit for n in ["BFMC"])),
)


@router.post(f"{GAMESPY_BFMC}/HttpHandler", responses=RESPONSES_DEF)
def process(request: BFMCRequest) -> BFMCResponse:
    handler = BFMCHandler(request)
    handler.handle()
    return handler.response
