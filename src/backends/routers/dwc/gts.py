from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rpc import protected_route
from backends.protocols.dwc.gts.handlers import PokemonGTSHandler
from backends.protocols.dwc.gts.requests import PokemonGTSRequest
from backends.protocols.dwc.gts.responses import PokemonGTSResponse
from backends.urls import DWC_GTS
from core.contracts.dwc.services import ServiceName, body_limit, rpc_token

router = APIRouter(
    tags=["DWC PokemonGTS"],
    route_class=protected_route(rpc_token, body_limit(ServiceName.GTS, "/internal/")),
)


@router.post(f"{DWC_GTS}/PacketHandler", responses=RESPONSES_DEF)
def process(request: PokemonGTSRequest) -> PokemonGTSResponse:
    handler = PokemonGTSHandler(request)
    handler.handle()
    return handler.response
