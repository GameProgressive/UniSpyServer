from fastapi import APIRouter, HTTPException
from fastapi import Request as HTTPRequest

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rpc import protected_route
from backends.protocols.ea.theater.handlers import TheaterHandler
from backends.protocols.ea.theater.requests import TheaterRequest
from backends.protocols.ea.theater.responses import TheaterResponse
from backends.urls import EA_THEATER
from core.contracts.listeners import ENDPOINTS, rpc_token
from core.contracts.routes import THEATER_ACTIONS, route_for

router = APIRouter(
    tags=["EA Theater"],
    route_class=protected_route(
        rpc_token,
        max(
            ENDPOINTS[n].limit
            for n in ["Theater", "TheaterServer", "TheaterUDP", "TheaterServerUDP"]
        ),
    ),
)


@router.post(f"{EA_THEATER}/FrameHandler", responses=RESPONSES_DEF)
def process(http: HTTPRequest, request: TheaterRequest) -> TheaterResponse:
    if http.scope["route"].path != route_for(request.listener, request):
        raise HTTPException(400, "Packet does not match operation")
    handler = TheaterHandler(request)
    handler.handle()
    return handler.response


for action in sorted(set(THEATER_ACTIONS.values())):
    router.add_api_route(
        f"{EA_THEATER}/{action}Handler",
        process,
        methods=["POST"],
        name=action + "Handler",
        responses=RESPONSES_DEF,
    )
