from fastapi import APIRouter

from backends.library.abstractions.rpc import protected_route, register_commands
from backends.protocols.sce.np import handlers
from backends.urls import SCE_NP
from core.contracts.listeners import ENDPOINTS, rpc_token

router = APIRouter(
    tags=["SCE NP"],
    route_class=protected_route(
        rpc_token, max(ENDPOINTS[n].limit for n in ["NP", "NPUDP"])
    ),
)


COMMANDS = (
    handlers.ConnectHandler,
    handlers.DisconnectHandler,
    handlers.KeepAliveHandler,
    handlers.BindAddressHandler,
    handlers.LogoutHandler,
    handlers.LoginHandler,
    handlers.CreateAccountHandler,
    handlers.AddFriendHandler,
    handlers.RemoveFriendHandler,
    handlers.BlockUserHandler,
    handlers.UnblockUserHandler,
    handlers.ListServersHandler,
    handlers.ListWorldsHandler,
    handlers.GetPeerAddressHandler,
    handlers.GetTicketHandler,
    handlers.UnsupportedHandler,
    handlers.InvalidHandler,
)
register_commands(router, SCE_NP, COMMANDS)
