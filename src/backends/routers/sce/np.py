from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rpc import protected_route
from backends.protocols.sce.np.handlers import NPHandler
from backends.protocols.sce.np.requests import NPRequest
from backends.protocols.sce.np.responses import NPResponse
from backends.urls import SCE_NP
from core.contracts.listeners import ENDPOINTS, rpc_token

router = APIRouter(
    tags=["SCE NP"],
    route_class=protected_route(
        rpc_token, max(ENDPOINTS[n].limit for n in ["NP", "NPUDP"])
    ),
)


@router.post(f"{SCE_NP}/FrameHandler", responses=RESPONSES_DEF)
def process(request: NPRequest) -> NPResponse:
    handler = NPHandler(request)
    handler.handle()
    return handler.response
