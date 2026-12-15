from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rpc import protected_route
from backends.protocols.dwc.terminal.handlers import PokemonGlobalTerminalHandler
from backends.protocols.dwc.terminal.requests import PokemonGlobalTerminalRequest
from backends.protocols.dwc.terminal.responses import PokemonGlobalTerminalResponse
from backends.urls import DWC_TERMINAL
from core.contracts.dwc.services import ServiceName, body_limit, rpc_token

router = APIRouter(
    tags=["DWC PokemonGlobalTerminal"],
    route_class=protected_route(rpc_token, body_limit(ServiceName.GEN4, "/internal/")),
)


@router.post(f"{DWC_TERMINAL}/PacketHandler", responses=RESPONSES_DEF)
def process(request: PokemonGlobalTerminalRequest) -> PokemonGlobalTerminalResponse:
    handler = PokemonGlobalTerminalHandler(request)
    handler.handle()
    return handler.response
