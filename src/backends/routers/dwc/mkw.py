from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rpc import protected_route
from backends.protocols.dwc.mkw.handlers import MKWRaceHandler
from backends.protocols.dwc.mkw.requests import MKWRaceRequest
from backends.protocols.dwc.mkw.responses import MKWRaceResponse
from backends.urls import DWC_MKW
from core.contracts.dwc.services import ServiceName, body_limit, rpc_token

router = APIRouter(
    tags=["DWC MKWRace"],
    route_class=protected_route(rpc_token, body_limit(ServiceName.MKW, "/internal/")),
)


@router.post(f"{DWC_MKW}/PacketHandler", responses=RESPONSES_DEF)
def process(request: MKWRaceRequest) -> MKWRaceResponse:
    handler = MKWRaceHandler(request)
    handler.handle()
    return handler.response
