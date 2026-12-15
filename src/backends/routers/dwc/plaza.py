from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rpc import protected_route
from backends.protocols.dwc.plaza.handlers import PokemonPlazaHandler
from backends.protocols.dwc.plaza.requests import PokemonPlazaRequest
from backends.protocols.dwc.plaza.responses import PokemonPlazaResponse
from backends.urls import DWC_PLAZA
from core.contracts.dwc.services import ServiceName, body_limit, rpc_token

router = APIRouter(
    tags=["DWC PokemonPlaza"],
    route_class=protected_route(rpc_token, body_limit(ServiceName.PLAZA, "/internal/")),
)


@router.post(f"{DWC_PLAZA}/PacketHandler", responses=RESPONSES_DEF)
def process(request: PokemonPlazaRequest) -> PokemonPlazaResponse:
    handler = PokemonPlazaHandler(request)
    handler.handle()
    return handler.response
