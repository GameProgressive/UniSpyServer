import asyncio
from fastapi import APIRouter

from backends.library.abstractions.rest import limited_route
from backends.protocols.gamespy.quic_relay.handlers import (
    AuthorizeHandler,
    LeaseHandler,
)
from backends.protocols.gamespy.quic_relay.requests import (
    AuthorizeRequest,
    LeaseRequest,
)
from backends.protocols.gamespy.quic_relay.responses import (
    AuthorizeResponse,
    LeaseResponse,
)

router = APIRouter(tags=["Relay"], route_class=limited_route(4096))


@router.post("/GameSpy/Relay/AuthorizePath")
def authorize(request: AuthorizeRequest) -> AuthorizeResponse:
    handler = AuthorizeHandler(request)
    handler.handle()
    return handler.response


@router.post("/GameSpy/Relay/Lease")
async def lease(request: LeaseRequest) -> LeaseResponse:
    # Allocations can call back while the originating synchronous route waits.
    handler = LeaseHandler(request)
    await asyncio.to_thread(handler.handle)
    return handler.response
