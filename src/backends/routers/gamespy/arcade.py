from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rpc import protected_route
from backends.protocols.gamespy.arcade.handlers import ArcadeHandler
from backends.protocols.gamespy.arcade.requests import ArcadeRequest
from backends.protocols.gamespy.arcade.responses import ArcadeResponse
from backends.urls import GAMESPY_ARCADE
from core.contracts.listeners import ENDPOINTS, rpc_token

router = APIRouter(
    tags=["GameSpy Arcade"],
    route_class=protected_route(rpc_token, max(ENDPOINTS[n].limit for n in ["Arcade"])),
)


@router.post(f"{GAMESPY_ARCADE}/HttpHandler", responses=RESPONSES_DEF)
def process(request: ArcadeRequest) -> ArcadeResponse:
    handler = ArcadeHandler(request)
    handler.handle()
    return handler.response
