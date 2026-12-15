from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rpc import protected_route
from backends.protocols.sce.dnas.handlers import DNASHandler
from backends.protocols.sce.dnas.requests import DNASRequest
from backends.protocols.sce.dnas.responses import DNASResponse
from backends.urls import SCE_DNAS
from core.contracts.listeners import ENDPOINTS, rpc_token

router = APIRouter(
    tags=["SCE DNAS"],
    route_class=protected_route(rpc_token, max(ENDPOINTS[n].limit for n in ["DNAS"])),
)


@router.post(f"{SCE_DNAS}/HttpHandler", responses=RESPONSES_DEF)
def process(request: DNASRequest) -> DNASResponse:
    handler = DNASHandler(request)
    handler.handle()
    return handler.response
