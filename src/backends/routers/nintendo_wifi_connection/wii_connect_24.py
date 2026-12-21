from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rest import limited_route
from backends.protocols.nintendo_wifi_connection.wii_connect_24.handlers import (
    WiiConnect24Handler,
)
from backends.protocols.nintendo_wifi_connection.wii_connect_24.requests import (
    WiiConnect24Request,
)
from backends.protocols.nintendo_wifi_connection.wii_connect_24.responses import (
    WiiConnect24Response,
)
from backends.urls import DWC_WC24
from core.contracts.nintendo_wifi_connection.services import ServiceName
from backends.protocols.nintendo_wifi_connection.limits import submission_limit

router = APIRouter(
    tags=["DWC WiiConnect24"],
    route_class=limited_route(submission_limit(ServiceName.WC24)),
)


@router.post(f"{DWC_WC24}/PacketHandler", responses=RESPONSES_DEF)
def process(request: WiiConnect24Request) -> WiiConnect24Response:
    handler = WiiConnect24Handler(request)
    handler.handle()
    return handler.response
