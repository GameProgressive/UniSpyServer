from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rpc import protected_route
from backends.protocols.ea.mangler.handlers import CNCManglerHandler
from backends.protocols.ea.mangler.requests import CNCManglerRequest
from backends.protocols.ea.mangler.responses import CNCManglerResponse
from backends.urls import EA_MANGLER
from core.contracts.listeners import ENDPOINTS, rpc_token

router = APIRouter(
    tags=["EA CNCMangler"],
    route_class=protected_route(
        rpc_token, max(ENDPOINTS[n].limit for n in ["CNCMangler"])
    ),
)


@router.post(f"{EA_MANGLER}/DatagramHandler", responses=RESPONSES_DEF)
def process(request: CNCManglerRequest) -> CNCManglerResponse:
    handler = CNCManglerHandler(request)
    handler.handle()
    return handler.response
