from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rpc import protected_route
from backends.protocols.dwc.gamesync.handlers import PokemonGameSyncHandler
from backends.protocols.dwc.gamesync.requests import PokemonGameSyncRequest
from backends.protocols.dwc.gamesync.responses import PokemonGameSyncResponse
from backends.urls import DWC_GAMESYNC
from core.contracts.dwc.services import ServiceName, body_limit, rpc_token

router = APIRouter(
    tags=["DWC PokemonGameSync"],
    route_class=protected_route(
        rpc_token, body_limit(ServiceName.GAMESYNC, "/internal/")
    ),
)


@router.post(f"{DWC_GAMESYNC}/PacketHandler", responses=RESPONSES_DEF)
def process(request: PokemonGameSyncRequest) -> PokemonGameSyncResponse:
    handler = PokemonGameSyncHandler(request)
    handler.handle()
    return handler.response
