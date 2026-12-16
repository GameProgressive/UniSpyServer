from fastapi import APIRouter

from backends.library.abstractions.rest import limited_route
from backends.protocols.gamespy.relay.handlers import AuthorizeHandler
from backends.protocols.gamespy.relay.requests import AuthorizeRequest
from backends.protocols.gamespy.relay.responses import AuthorizeResponse

router = APIRouter(tags=["Relay"], route_class=limited_route(4096))


@router.post("/GameSpy/Relay/AuthorizePath")
def authorize(request: AuthorizeRequest) -> AuthorizeResponse:
    handler = AuthorizeHandler(request)
    handler.handle()
    return handler.response
