from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rpc import protected_route
from backends.protocols.sce.mas.handlers import MASHandler
from backends.protocols.sce.mas.requests import MASRequest
from backends.protocols.sce.mas.responses import MASResponse
from backends.urls import SCE_MAS
from core.contracts.listeners import ENDPOINTS, rpc_token

router = APIRouter(
    tags=["SCE MAS"],
    route_class=protected_route(rpc_token, max(ENDPOINTS[n].limit for n in ["MAS"])),
)


@router.post(f"{SCE_MAS}/FrameHandler", responses=RESPONSES_DEF)
def process(request: MASRequest) -> MASResponse:
    handler = MASHandler(request)
    handler.handle()
    return handler.response
