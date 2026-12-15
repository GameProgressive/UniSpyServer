from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rpc import protected_route
from backends.protocols.dwc.vldt.handlers import PokemonValidationHandler
from backends.protocols.dwc.vldt.requests import PokemonValidationRequest
from backends.protocols.dwc.vldt.responses import PokemonValidationResponse
from backends.urls import DWC_VLDT
from core.contracts.dwc.services import ServiceName, body_limit, rpc_token

router = APIRouter(
    tags=["DWC PokemonValidation"],
    route_class=protected_route(rpc_token, body_limit(ServiceName.VLDT, "/internal/")),
)


@router.post(f"{DWC_VLDT}/PacketHandler", responses=RESPONSES_DEF)
def process(request: PokemonValidationRequest) -> PokemonValidationResponse:
    handler = PokemonValidationHandler(request)
    handler.handle()
    return handler.response
