from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rpc import protected_route
from backends.protocols.ea.fesl.handlers import FESLHandler
from backends.protocols.ea.fesl.requests import FESLRequest
from backends.protocols.ea.fesl.responses import FESLResponse
from backends.urls import EA_FESL
from core.contracts.listeners import ENDPOINTS, rpc_token

router = APIRouter(
    tags=["EA FESL"],
    route_class=protected_route(
        rpc_token, max(ENDPOINTS[n].limit for n in ["FESL", "FESLServer"])
    ),
)


@router.post(f"{EA_FESL}/FrameHandler", responses=RESPONSES_DEF)
def process(request: FESLRequest) -> FESLResponse:
    handler = FESLHandler(request)
    handler.handle()
    return handler.response
