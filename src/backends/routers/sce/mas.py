from fastapi import APIRouter

from backends.library.abstractions.rpc import protected_route, register_commands
from backends.protocols.sce.mas import handlers
from backends.urls import SCE_MAS
from core.contracts.listeners import ENDPOINTS, rpc_token

router = APIRouter(
    tags=["SCE MAS"],
    route_class=protected_route(rpc_token, max(ENDPOINTS[n].limit for n in ["MAS"])),
)


COMMANDS = (
    handlers.ConnectHandler,
    handlers.DisconnectHandler,
    handlers.KeepAliveHandler,
    handlers.AuthorizeHandler,
    handlers.EchoHandler,
    handlers.BeginSessionHandler,
    handlers.ConfirmSessionHandler,
    handlers.ServerVersionHandler,
    handlers.GetMyAddressHandler,
    handlers.CreateAccountHandler,
    handlers.LoginHandler,
    handlers.LogoutHandler,
    handlers.EndSessionHandler,
)
register_commands(router, SCE_MAS, COMMANDS)
