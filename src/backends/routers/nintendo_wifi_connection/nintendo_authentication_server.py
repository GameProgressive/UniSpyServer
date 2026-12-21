from fastapi import APIRouter, HTTPException
from fastapi import Request as HTTPRequest

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rest import limited_route
from backends.protocols.nintendo_wifi_connection.nintendo_authentication_server.handlers import (
    NASHandler,
)
from backends.protocols.nintendo_wifi_connection.nintendo_authentication_server.requests import (
    NASRequest,
)
from backends.protocols.nintendo_wifi_connection.nintendo_authentication_server.responses import (
    NASResponse,
)
from backends.urls import DWC_NAS
from core.contracts.nintendo_wifi_connection.services import ServiceName
from backends.protocols.nintendo_wifi_connection.limits import submission_limit
from core.contracts.routes import NAS_ACTIONS

router = APIRouter(
    tags=["DWC NAS"],
    route_class=limited_route(submission_limit(ServiceName.NAS)),
)


@router.post(f"{DWC_NAS}/PacketHandler", responses=RESPONSES_DEF)
def process(http: HTTPRequest, request: NASRequest) -> NASResponse:
    if http.scope["route"].path != f"{DWC_NAS}/{request.data.operation}Handler":
        raise HTTPException(400, "Packet does not match operation")
    handler = NASHandler(request)
    handler.handle()
    return handler.response


for action in sorted(set(NAS_ACTIONS.values()) | {"FilterWords"}):
    router.add_api_route(
        f"{DWC_NAS}/{action}Handler",
        process,
        methods=["POST"],
        name=action + "Handler",
        responses=RESPONSES_DEF,
    )
