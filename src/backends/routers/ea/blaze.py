from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rpc import protected_route
from backends.protocols.ea.blaze.handlers import BlazeRedirectorHandler
from backends.protocols.ea.blaze.requests import BlazeRedirectorRequest
from backends.protocols.ea.blaze.responses import BlazeRedirectorResponse
from backends.urls import EA_BLAZE
from core.contracts.listeners import ENDPOINTS, rpc_token

router = APIRouter(
    tags=["EA BlazeRedirector"],
    route_class=protected_route(
        rpc_token, max(ENDPOINTS[n].limit for n in ["BlazeRedirector"])
    ),
)


@router.post(f"{EA_BLAZE}/GetServerInstanceHandler", responses=RESPONSES_DEF)
def process(request: BlazeRedirectorRequest) -> BlazeRedirectorResponse:
    handler = BlazeRedirectorHandler(request)
    handler.handle()
    return handler.response
