from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rest import limited_route
from backends.protocols.nintendo_wifi_connection.pokemon_global_terminal.handlers import (
    PokemonGlobalTerminalHandler,
)
from backends.protocols.nintendo_wifi_connection.pokemon_global_terminal.requests import (
    PokemonGlobalTerminalRequest,
)
from backends.protocols.nintendo_wifi_connection.pokemon_global_terminal.responses import (
    PokemonGlobalTerminalResponse,
)
from backends.urls import DWC_TERMINAL
from core.contracts.nintendo_wifi_connection.services import ServiceName
from backends.protocols.nintendo_wifi_connection.limits import submission_limit

router = APIRouter(
    tags=["DWC PokemonGlobalTerminal"],
    route_class=limited_route(submission_limit(ServiceName.GEN4)),
)


@router.post(f"{DWC_TERMINAL}/PacketHandler", responses=RESPONSES_DEF)
def process(request: PokemonGlobalTerminalRequest) -> PokemonGlobalTerminalResponse:
    handler = PokemonGlobalTerminalHandler(request)
    handler.handle()
    return handler.response
