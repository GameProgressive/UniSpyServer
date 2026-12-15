from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rpc import protected_route
from backends.protocols.sce.muis.handlers import MUISHandler
from backends.protocols.sce.muis.requests import MUISRequest
from backends.protocols.sce.muis.responses import MUISResponse
from backends.urls import SCE_MUIS
from core.contracts.listeners import ENDPOINTS, rpc_token

router = APIRouter(
    tags=["SCE MUIS"],
    route_class=protected_route(
        rpc_token, max(ENDPOINTS[n].limit for n in ["MUIS", "MUISApi"])
    ),
)


@router.post(f"{SCE_MUIS}/FrameHandler", responses=RESPONSES_DEF)
def process(request: MUISRequest) -> MUISResponse:
    handler = MUISHandler(request)
    handler.handle()
    return handler.response
