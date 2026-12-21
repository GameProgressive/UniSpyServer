from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rest import limited_route
from backends.protocols.nintendo_wifi_connection.pokemon_global_trade_station.handlers import (
    PokemonGTSHandler,
)
from backends.protocols.nintendo_wifi_connection.pokemon_global_trade_station.requests import (
    PokemonGTSRequest,
)
from backends.protocols.nintendo_wifi_connection.pokemon_global_trade_station.responses import (
    PokemonGTSResponse,
)
from backends.urls import DWC_GTS
from core.contracts.nintendo_wifi_connection.services import ServiceName
from backends.protocols.nintendo_wifi_connection.limits import submission_limit

router = APIRouter(
    tags=["DWC PokemonGTS"],
    route_class=limited_route(submission_limit(ServiceName.GTS)),
)


@router.post(f"{DWC_GTS}/PacketHandler", responses=RESPONSES_DEF)
def process(request: PokemonGTSRequest) -> PokemonGTSResponse:
    handler = PokemonGTSHandler(request)
    handler.handle()
    return handler.response
