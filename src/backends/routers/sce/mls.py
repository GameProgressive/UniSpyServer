from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rpc import protected_route
from backends.protocols.sce.mls.handlers import MLSHandler
from backends.protocols.sce.mls.requests import MLSRequest
from backends.protocols.sce.mls.responses import MLSResponse
from backends.urls import SCE_MLS
from core.contracts.listeners import ENDPOINTS, rpc_token

router = APIRouter(
    tags=["SCE MLS"],
    route_class=protected_route(rpc_token, max(ENDPOINTS[n].limit for n in ["MLS"])),
)


@router.post(f"{SCE_MLS}/FrameHandler", responses=RESPONSES_DEF)
def process(request: MLSRequest) -> MLSResponse:
    handler = MLSHandler(request)
    handler.handle()
    return handler.response
