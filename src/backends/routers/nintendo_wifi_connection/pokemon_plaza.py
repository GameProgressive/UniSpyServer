from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rest import limited_route
from backends.protocols.nintendo_wifi_connection.pokemon_plaza.handlers import (
    PokemonPlazaHandler,
)
from backends.protocols.nintendo_wifi_connection.pokemon_plaza.requests import (
    PokemonPlazaRequest,
)
from backends.protocols.nintendo_wifi_connection.pokemon_plaza.responses import (
    PokemonPlazaResponse,
)
from backends.urls import DWC_PLAZA
from core.contracts.nintendo_wifi_connection.services import ServiceName
from backends.protocols.nintendo_wifi_connection.limits import submission_limit

router = APIRouter(
    tags=["DWC PokemonPlaza"],
    route_class=limited_route(submission_limit(ServiceName.PLAZA)),
)


@router.post(f"{DWC_PLAZA}/PacketHandler", responses=RESPONSES_DEF)
def process(request: PokemonPlazaRequest) -> PokemonPlazaResponse:
    handler = PokemonPlazaHandler(request)
    handler.handle()
    return handler.response
