from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rest import limited_route
from backends.protocols.nintendo_wifi_connection.game_stats_2.handlers import (
    GameStats2Handler,
)
from backends.protocols.nintendo_wifi_connection.game_stats_2.requests import (
    GameStats2Request,
)
from backends.protocols.nintendo_wifi_connection.game_stats_2.responses import (
    GameStats2Response,
)
from backends.urls import DWC_GAMESTATS2
from core.contracts.nintendo_wifi_connection.services import ServiceName
from backends.protocols.nintendo_wifi_connection.limits import submission_limit

router = APIRouter(
    tags=["DWC GameStats2"],
    route_class=limited_route(submission_limit(ServiceName.STATS)),
)


@router.post(f"{DWC_GAMESTATS2}/PacketHandler", responses=RESPONSES_DEF)
def process(request: GameStats2Request) -> GameStats2Response:
    handler = GameStats2Handler(request)
    handler.handle()
    return handler.response
