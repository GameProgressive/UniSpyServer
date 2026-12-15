from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rpc import protected_route
from backends.protocols.dwc.gamestats2.handlers import GameStats2Handler
from backends.protocols.dwc.gamestats2.requests import GameStats2Request
from backends.protocols.dwc.gamestats2.responses import GameStats2Response
from backends.urls import DWC_GAMESTATS2
from core.contracts.dwc.services import ServiceName, body_limit, rpc_token

router = APIRouter(
    tags=["DWC GameStats2"],
    route_class=protected_route(rpc_token, body_limit(ServiceName.STATS, "/internal/")),
)


@router.post(f"{DWC_GAMESTATS2}/PacketHandler", responses=RESPONSES_DEF)
def process(request: GameStats2Request) -> GameStats2Response:
    handler = GameStats2Handler(request)
    handler.handle()
    return handler.response
