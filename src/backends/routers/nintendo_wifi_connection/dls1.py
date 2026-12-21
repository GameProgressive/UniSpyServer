from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rest import limited_route
from backends.protocols.nintendo_wifi_connection.dls1.handlers import DLS1Handler
from backends.protocols.nintendo_wifi_connection.dls1.requests import DLS1Request
from backends.protocols.nintendo_wifi_connection.dls1.responses import DLS1Response
from backends.urls import DWC_DLS1
from core.contracts.nintendo_wifi_connection.services import ServiceName
from backends.protocols.nintendo_wifi_connection.limits import submission_limit

router = APIRouter(
    tags=["DWC DLS1"],
    route_class=limited_route(submission_limit(ServiceName.DLS1)),
)


@router.post(f"{DWC_DLS1}/PacketHandler", responses=RESPONSES_DEF)
def process(request: DLS1Request) -> DLS1Response:
    handler = DLS1Handler(request)
    handler.handle()
    return handler.response
