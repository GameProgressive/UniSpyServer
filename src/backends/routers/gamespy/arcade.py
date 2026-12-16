from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rest import limited_route
from backends.protocols.gamespy.arcade.handlers import ArcadeHandler
from backends.protocols.gamespy.arcade.requests import ArcadeRequest
from backends.protocols.gamespy.arcade.responses import ArcadeResponse
from backends.urls import GAMESPY_ARCADE
from core.contracts.listeners import ENDPOINTS

router = APIRouter(
    tags=["GameSpy Arcade"],
    route_class=limited_route(max(ENDPOINTS[n].limit for n in ["Arcade"])),
)


@router.post(f"{GAMESPY_ARCADE}/HttpHandler", responses=RESPONSES_DEF)
def process(request: ArcadeRequest) -> ArcadeResponse:
    handler = ArcadeHandler(request)
    handler.handle()
    return handler.response
