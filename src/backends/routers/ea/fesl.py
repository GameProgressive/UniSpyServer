from fastapi import APIRouter, HTTPException
from fastapi import Request as HTTPRequest

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rpc import protected_route
from backends.protocols.ea.fesl.handlers import FESLHandler
from backends.protocols.ea.fesl.requests import FESLRequest
from backends.protocols.ea.fesl.responses import FESLResponse
from backends.urls import EA_FESL
from core.contracts.listeners import ENDPOINTS, rpc_token
from core.contracts.routes import FESL_ACTIONS, route_for

router = APIRouter(
    tags=["EA FESL"],
    route_class=protected_route(
        rpc_token, max(ENDPOINTS[n].limit for n in ["FESL", "FESLServer"])
    ),
)


@router.post(f"{EA_FESL}/FrameHandler", responses=RESPONSES_DEF)
def process(http: HTTPRequest, request: FESLRequest) -> FESLResponse:
    if http.scope["route"].path != route_for(request.listener, request):
        raise HTTPException(400, "Packet does not match operation")
    handler = FESLHandler(request)
    handler.handle()
    return handler.response


for action in sorted(set(FESL_ACTIONS.values())):
    router.add_api_route(
        f"{EA_FESL}/{action}Handler",
        process,
        methods=["POST"],
        name=action + "Handler",
        responses=RESPONSES_DEF,
    )
