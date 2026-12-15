from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rpc import protected_route
from backends.protocols.dwc.wapp.handlers import WAPPHandler
from backends.protocols.dwc.wapp.requests import WAPPRequest
from backends.protocols.dwc.wapp.responses import WAPPResponse
from backends.urls import DWC_WAPP
from core.contracts.dwc.services import ServiceName, body_limit, rpc_token

router = APIRouter(
    tags=["DWC WAPP"],
    route_class=protected_route(rpc_token, body_limit(ServiceName.WAPP, "/internal/")),
)


@router.post(f"{DWC_WAPP}/PacketHandler", responses=RESPONSES_DEF)
def process(request: WAPPRequest) -> WAPPResponse:
    handler = WAPPHandler(request)
    handler.handle()
    return handler.response
