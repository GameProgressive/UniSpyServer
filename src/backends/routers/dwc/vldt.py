from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rest import limited_route
from backends.protocols.dwc.vldt.handlers import PokemonValidationHandler
from backends.protocols.dwc.vldt.requests import PokemonValidationRequest
from backends.protocols.dwc.vldt.responses import PokemonValidationResponse
from backends.urls import DWC_VLDT
from core.contracts.dwc.services import ServiceName, body_limit

router = APIRouter(
    tags=["DWC PokemonValidation"],
    route_class=limited_route(body_limit(ServiceName.VLDT, "/internal/")),
)


@router.post(f"{DWC_VLDT}/PacketHandler", responses=RESPONSES_DEF)
def process(request: PokemonValidationRequest) -> PokemonValidationResponse:
    handler = PokemonValidationHandler(request)
    handler.handle()
    return handler.response
