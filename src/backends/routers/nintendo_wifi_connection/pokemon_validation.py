from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rest import limited_route
from backends.protocols.nintendo_wifi_connection.pokemon_validation.handlers import (
    PokemonValidationHandler,
)
from backends.protocols.nintendo_wifi_connection.pokemon_validation.requests import (
    PokemonValidationRequest,
)
from backends.protocols.nintendo_wifi_connection.pokemon_validation.responses import (
    PokemonValidationResponse,
)
from backends.urls import DWC_VLDT
from core.contracts.nintendo_wifi_connection.services import ServiceName
from backends.protocols.nintendo_wifi_connection.limits import submission_limit

router = APIRouter(
    tags=["DWC PokemonValidation"],
    route_class=limited_route(submission_limit(ServiceName.VLDT)),
)


@router.post(f"{DWC_VLDT}/PacketHandler", responses=RESPONSES_DEF)
def process(request: PokemonValidationRequest) -> PokemonValidationResponse:
    handler = PokemonValidationHandler(request)
    handler.handle()
    return handler.response
