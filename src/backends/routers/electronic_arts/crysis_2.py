from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rest import limited_route
from backends.protocols.electronic_arts.crysis_2.handlers import Crysis2Handler
from backends.protocols.electronic_arts.crysis_2.requests import Crysis2Request
from backends.protocols.electronic_arts.crysis_2.responses import Crysis2Response
from backends.urls import EA_CRYSIS2
from core.contracts.listeners import ENDPOINTS

router = APIRouter(
    tags=["EA Crysis2"],
    route_class=limited_route(max(ENDPOINTS[n].limit for n in ["Crysis2"])),
)


@router.post(f"{EA_CRYSIS2}/HttpHandler", responses=RESPONSES_DEF)
def process(request: Crysis2Request) -> Crysis2Response:
    handler = Crysis2Handler(request)
    handler.handle()
    return handler.response
