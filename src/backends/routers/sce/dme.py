from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rpc import protected_route
from backends.protocols.sce.dme.handlers import DMEHandler
from backends.protocols.sce.dme.requests import DMERequest
from backends.protocols.sce.dme.responses import DMEResponse
from backends.urls import SCE_DME
from core.contracts.listeners import ENDPOINTS, rpc_token

router = APIRouter(
    tags=["SCE DME"],
    route_class=protected_route(
        rpc_token, max(ENDPOINTS[n].limit for n in ["DME", "DMEUDP", "DMENat"])
    ),
)


@router.post(f"{SCE_DME}/FrameHandler", responses=RESPONSES_DEF)
def process(request: DMERequest) -> DMEResponse:
    handler = DMEHandler(request)
    handler.handle()
    return handler.response
