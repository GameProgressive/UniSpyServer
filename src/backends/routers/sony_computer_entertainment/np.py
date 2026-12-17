from fastapi import APIRouter

from backends.library.abstractions.rest import limited_route, register_commands
from backends.protocols.sony_computer_entertainment.np import handlers
from backends.urls import SCE_NP
from core.contracts.listeners import ENDPOINTS

router = APIRouter(
    tags=["SCE NP"],
    route_class=limited_route(max(ENDPOINTS[n].limit for n in ["NP", "NPUDP"])),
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
