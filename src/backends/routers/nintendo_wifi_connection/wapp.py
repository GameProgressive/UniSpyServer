from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rest import limited_route
from backends.protocols.nintendo_wifi_connection.wapp.handlers import WAPPHandler
from backends.protocols.nintendo_wifi_connection.wapp.requests import WAPPRequest
from backends.protocols.nintendo_wifi_connection.wapp.responses import WAPPResponse
from backends.urls import DWC_WAPP
from core.contracts.nintendo_wifi_connection.services import ServiceName
from backends.protocols.nintendo_wifi_connection.limits import submission_limit

router = APIRouter(
    tags=["DWC WAPP"],
    route_class=limited_route(submission_limit(ServiceName.WAPP)),
)


@router.post(f"{DWC_WAPP}/PacketHandler", responses=RESPONSES_DEF)
def process(request: WAPPRequest) -> WAPPResponse:
    handler = WAPPHandler(request)
    handler.handle()
    return handler.response
