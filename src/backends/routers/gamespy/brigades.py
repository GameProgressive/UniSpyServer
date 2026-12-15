from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rpc import protected_route
from backends.protocols.gamespy.brigades.handlers import BrigadesHandler
from backends.protocols.gamespy.brigades.requests import BrigadesRequest
from backends.protocols.gamespy.brigades.responses import BrigadesResponse
from backends.urls import GAMESPY_BRIGADES
from core.contracts.listeners import ENDPOINTS, rpc_token

router = APIRouter(
    tags=["GameSpy Brigades"],
    route_class=protected_route(
        rpc_token, max(ENDPOINTS[n].limit for n in ["Brigades"])
    ),
)


@router.post(f"{GAMESPY_BRIGADES}/HttpHandler", responses=RESPONSES_DEF)
def process(request: BrigadesRequest) -> BrigadesResponse:
    handler = BrigadesHandler(request)
    handler.handle()
    return handler.response
