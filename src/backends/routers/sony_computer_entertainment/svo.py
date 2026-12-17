from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rest import limited_route
from backends.protocols.sony_computer_entertainment.svo.handlers import SVOHandler
from backends.protocols.sony_computer_entertainment.svo.requests import SVORequest
from backends.protocols.sony_computer_entertainment.svo.responses import SVOResponse
from backends.urls import SCE_SVO
from core.contracts.listeners import ENDPOINTS

router = APIRouter(
    tags=["SCE SVO"],
    route_class=limited_route(max(ENDPOINTS[n].limit for n in ["SVO", "SVOExtra"])),
)


@router.post(f"{SCE_SVO}/HttpHandler", responses=RESPONSES_DEF)
def process(request: SVORequest) -> SVOResponse:
    handler = SVOHandler(request)
    handler.handle()
    return handler.response
