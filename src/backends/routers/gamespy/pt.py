from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rpc import protected_route
from backends.protocols.gamespy.pt.handlers import PTHandler
from backends.protocols.gamespy.pt.requests import PTRequest
from backends.protocols.gamespy.pt.responses import PTResponse
from backends.urls import GAMESPY_PT
from core.contracts.listeners import ENDPOINTS, rpc_token

router = APIRouter(
    tags=["GameSpy PT"],
    route_class=protected_route(rpc_token, max(ENDPOINTS[n].limit for n in ["PT"])),
)


@router.post(f"{GAMESPY_PT}/HttpHandler", responses=RESPONSES_DEF)
def process(request: PTRequest) -> PTResponse:
    handler = PTHandler(request)
    handler.handle()
    return handler.response
