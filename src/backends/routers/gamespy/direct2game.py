from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rpc import protected_route
from backends.protocols.gamespy.direct2game.handlers import Direct2GameHandler
from backends.protocols.gamespy.direct2game.requests import Direct2GameRequest
from backends.protocols.gamespy.direct2game.responses import Direct2GameResponse
from backends.urls import GAMESPY_DIRECT2GAME
from core.contracts.listeners import ENDPOINTS, rpc_token

router = APIRouter(
    tags=["GameSpy Direct2Game"],
    route_class=protected_route(
        rpc_token, max(ENDPOINTS[n].limit for n in ["Direct2Game"])
    ),
)


@router.post(f"{GAMESPY_DIRECT2GAME}/HttpHandler", responses=RESPONSES_DEF)
def process(request: Direct2GameRequest) -> Direct2GameResponse:
    handler = Direct2GameHandler(request)
    handler.handle()
    return handler.response
