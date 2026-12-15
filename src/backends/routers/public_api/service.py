from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rpc import protected_route
from backends.protocols.public_api.service.handlers import CatalogHandler
from backends.protocols.public_api.service.requests import CatalogRequest
from backends.protocols.public_api.service.responses import CatalogResponse
from backends.urls import PUBLIC_API_SERVICE
from core.contracts.listeners import ENDPOINTS, rpc_token

router = APIRouter(
    tags=["PublicAPI Catalog"],
    route_class=protected_route(
        rpc_token, max(ENDPOINTS[n].limit for n in ["PublicAPI"])
    ),
)


@router.post(f"{PUBLIC_API_SERVICE}/HttpHandler", responses=RESPONSES_DEF)
def process(request: CatalogRequest) -> CatalogResponse:
    handler = CatalogHandler(request)
    handler.handle()
    return handler.response
