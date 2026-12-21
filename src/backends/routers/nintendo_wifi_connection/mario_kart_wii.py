from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rest import limited_route
from backends.protocols.nintendo_wifi_connection.mario_kart_wii.handlers import (
    MKWRaceHandler,
)
from backends.protocols.nintendo_wifi_connection.mario_kart_wii.requests import (
    MKWRaceRequest,
)
from backends.protocols.nintendo_wifi_connection.mario_kart_wii.responses import (
    MKWRaceResponse,
)
from backends.urls import DWC_MKW
from core.contracts.nintendo_wifi_connection.services import ServiceName
from backends.protocols.nintendo_wifi_connection.limits import submission_limit

router = APIRouter(
    tags=["DWC MKWRace"],
    route_class=limited_route(submission_limit(ServiceName.MKW)),
)


@router.post(f"{DWC_MKW}/PacketHandler", responses=RESPONSES_DEF)
def process(request: MKWRaceRequest) -> MKWRaceResponse:
    handler = MKWRaceHandler(request)
    handler.handle()
    return handler.response
