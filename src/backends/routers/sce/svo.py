from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rpc import protected_route
from backends.protocols.sce.svo.handlers import SVOHandler
from backends.protocols.sce.svo.requests import SVORequest
from backends.protocols.sce.svo.responses import SVOResponse
from backends.urls import SCE_SVO
from core.contracts.listeners import ENDPOINTS, rpc_token

router = APIRouter(
    tags=["SCE SVO"],
    route_class=protected_route(
        rpc_token, max(ENDPOINTS[n].limit for n in ["SVO", "SVOExtra"])
    ),
)


@router.post(f"{SCE_SVO}/HttpHandler", responses=RESPONSES_DEF)
def process(request: SVORequest) -> SVOResponse:
    handler = SVOHandler(request)
    handler.handle()
    return handler.response
