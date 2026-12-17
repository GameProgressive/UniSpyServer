from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rest import limited_route
from backends.protocols.gamespy.patch_tracking.handlers import PTHandler
from backends.protocols.gamespy.patch_tracking.requests import PTRequest
from backends.protocols.gamespy.patch_tracking.responses import PTResponse
from backends.urls import GAMESPY_PT
from core.contracts.listeners import ENDPOINTS

router = APIRouter(
    tags=["GameSpy PT"],
    route_class=limited_route(max(ENDPOINTS[n].limit for n in ["PT"])),
)


@router.post(f"{GAMESPY_PT}/HttpHandler", responses=RESPONSES_DEF)
def process(request: PTRequest) -> PTResponse:
    handler = PTHandler(request)
    handler.handle()
    return handler.response
