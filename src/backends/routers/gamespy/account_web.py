from fastapi import APIRouter

from backends.library.abstractions.contracts import RESPONSES_DEF
from backends.library.abstractions.rpc import protected_route
from backends.protocols.gamespy.account_web.handlers import AccountWebHandler
from backends.protocols.gamespy.account_web.requests import AccountWebRequest
from backends.protocols.gamespy.account_web.responses import AccountWebResponse
from backends.urls import GAMESPY_ACCOUNT_WEB
from core.contracts.listeners import ENDPOINTS, rpc_token

router = APIRouter(
    tags=["GameSpy AccountWeb"],
    route_class=protected_route(
        rpc_token, max(ENDPOINTS[n].limit for n in ["AccountWeb"])
    ),
)


@router.post(f"{GAMESPY_ACCOUNT_WEB}/HttpHandler", responses=RESPONSES_DEF)
def process(request: AccountWebRequest) -> AccountWebResponse:
    handler = AccountWebHandler(request)
    handler.handle()
    return handler.response
