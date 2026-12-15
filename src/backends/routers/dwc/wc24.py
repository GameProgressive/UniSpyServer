from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rpc import protected_route
from backends.protocols.dwc.wc24.handlers import WiiConnect24Handler
from backends.protocols.dwc.wc24.requests import WiiConnect24Request
from backends.protocols.dwc.wc24.responses import WiiConnect24Response
from backends.urls import DWC_WC24
from core.contracts.dwc.services import ServiceName, body_limit, rpc_token

router = APIRouter(
    tags=["DWC WiiConnect24"],
    route_class=protected_route(rpc_token, body_limit(ServiceName.WC24, "/internal/")),
)


@router.post(f"{DWC_WC24}/PacketHandler", responses=RESPONSES_DEF)
def process(request: WiiConnect24Request) -> WiiConnect24Response:
    handler = WiiConnect24Handler(request)
    handler.handle()
    return handler.response
