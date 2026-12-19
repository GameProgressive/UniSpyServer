import asyncio

from fastapi import APIRouter

from backends.library.abstractions.rest import limited_route
from backends.services.relay.handlers import AuthorizeHandler, LeaseHandler
from backends.services.relay.requests import AuthorizeRequest, LeaseRequest
from backends.services.relay.responses import AuthorizeResponse, LeaseResponse

router = APIRouter(tags=["Relay"], route_class=limited_route(4096))


@router.post("/GameSpy/Relay/Lease", include_in_schema=False)
@router.post("/Relay/Lease")
async def lease(request: LeaseRequest) -> LeaseResponse:
    # Allocations can call back while the originating synchronous route waits.
    handler = LeaseHandler(request)
    await asyncio.to_thread(handler.handle)
    return handler.response


@router.post("/GameSpy/Relay/AuthorizePath", include_in_schema=False)
@router.post("/Relay/AuthorizePath")
def authorize_path(request: AuthorizeRequest) -> AuthorizeResponse:
    handler = AuthorizeHandler(request)
    handler.handle()
    return handler.response
