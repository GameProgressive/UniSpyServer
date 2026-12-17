from fastapi import APIRouter

from backends.library.abstractions.rest import limited_route, register_commands
from backends.protocols.sony_computer_entertainment.medius_authentication_server import (
    handlers,
)
from backends.urls import SCE_MAS
from core.contracts.listeners import ENDPOINTS

router = APIRouter(
    tags=["SCE MAS"],
    route_class=limited_route(max(ENDPOINTS[n].limit for n in ["MAS"])),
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
