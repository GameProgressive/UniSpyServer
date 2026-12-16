from fastapi import APIRouter

from backends.library.abstractions.rpc import protected_route
from backends.protocols.gamespy.relay.handlers import AuthorizeHandler
from backends.protocols.gamespy.relay.requests import AuthorizeRequest
from backends.protocols.gamespy.relay.responses import AuthorizeResponse
from core.contracts.listeners import rpc_token

router = APIRouter(tags=["Relay"], route_class=protected_route(rpc_token, 4096))


@router.post("/GameSpy/Relay/AuthorizePath")
def authorize(request: AuthorizeRequest) -> AuthorizeResponse:
    handler = AuthorizeHandler(request)
    handler.handle()
    return handler.response
