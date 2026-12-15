from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rpc import protected_route
from backends.protocols.team17.content.handlers import Team17Handler
from backends.protocols.team17.content.requests import Team17Request
from backends.protocols.team17.content.responses import Team17Response
from backends.urls import TEAM17_CONTENT
from core.contracts.listeners import ENDPOINTS, rpc_token

router = APIRouter(
    tags=["Team17 Team17"],
    route_class=protected_route(rpc_token, max(ENDPOINTS[n].limit for n in ["Team17"])),
)


@router.post(f"{TEAM17_CONTENT}/HttpHandler", responses=RESPONSES_DEF)
def process(request: Team17Request) -> Team17Response:
    handler = Team17Handler(request)
    handler.handle()
    return handler.response
