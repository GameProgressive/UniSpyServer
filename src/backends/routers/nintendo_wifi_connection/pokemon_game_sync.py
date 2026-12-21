from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rest import limited_route
from backends.protocols.nintendo_wifi_connection.pokemon_game_sync.handlers import (
    PokemonGameSyncHandler,
)
from backends.protocols.nintendo_wifi_connection.pokemon_game_sync.requests import (
    PokemonGameSyncRequest,
)
from backends.protocols.nintendo_wifi_connection.pokemon_game_sync.responses import (
    PokemonGameSyncResponse,
)
from backends.urls import DWC_GAMESYNC
from core.contracts.nintendo_wifi_connection.services import ServiceName
from backends.protocols.nintendo_wifi_connection.limits import submission_limit

router = APIRouter(
    tags=["DWC PokemonGameSync"],
    route_class=limited_route(submission_limit(ServiceName.GAMESYNC)),
)


@router.post(f"{DWC_GAMESYNC}/PacketHandler", responses=RESPONSES_DEF)
def process(request: PokemonGameSyncRequest) -> PokemonGameSyncResponse:
    handler = PokemonGameSyncHandler(request)
    handler.handle()
    return handler.response
