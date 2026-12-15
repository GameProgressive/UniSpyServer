from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rpc import protected_route
from backends.protocols.ea.crysis2.handlers import Crysis2Handler
from backends.protocols.ea.crysis2.requests import Crysis2Request
from backends.protocols.ea.crysis2.responses import Crysis2Response
from backends.urls import EA_CRYSIS2
from core.contracts.listeners import ENDPOINTS, rpc_token

router = APIRouter(
    tags=["EA Crysis2"],
    route_class=protected_route(
        rpc_token, max(ENDPOINTS[n].limit for n in ["Crysis2"])
    ),
)


@router.post(f"{EA_CRYSIS2}/HttpHandler", responses=RESPONSES_DEF)
def process(request: Crysis2Request) -> Crysis2Response:
    handler = Crysis2Handler(request)
    handler.handle()
    return handler.response
