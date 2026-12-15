from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rpc import protected_route
from backends.protocols.ea.theater.handlers import TheaterHandler
from backends.protocols.ea.theater.requests import TheaterRequest
from backends.protocols.ea.theater.responses import TheaterResponse
from backends.urls import EA_THEATER
from core.contracts.listeners import ENDPOINTS, rpc_token

router = APIRouter(
    tags=["EA Theater"],
    route_class=protected_route(
        rpc_token,
        max(
            ENDPOINTS[n].limit
            for n in ["Theater", "TheaterServer", "TheaterUDP", "TheaterServerUDP"]
        ),
    ),
)


@router.post(f"{EA_THEATER}/FrameHandler", responses=RESPONSES_DEF)
def process(request: TheaterRequest) -> TheaterResponse:
    handler = TheaterHandler(request)
    handler.handle()
    return handler.response
