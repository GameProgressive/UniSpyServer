from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rpc import protected_route
from backends.protocols.dwc.nas.handlers import NASHandler
from backends.protocols.dwc.nas.requests import NASRequest
from backends.protocols.dwc.nas.responses import NASResponse
from backends.urls import DWC_NAS
from core.contracts.dwc.services import ServiceName, body_limit, rpc_token

router = APIRouter(
    tags=["DWC NAS"],
    route_class=protected_route(rpc_token, body_limit(ServiceName.NAS, "/internal/")),
)


@router.post(f"{DWC_NAS}/PacketHandler", responses=RESPONSES_DEF)
def process(request: NASRequest) -> NASResponse:
    handler = NASHandler(request)
    handler.handle()
    return handler.response
