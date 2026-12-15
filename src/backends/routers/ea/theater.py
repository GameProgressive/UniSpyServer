from fastapi import APIRouter

from backends.library.abstractions.rpc import protected_route, register_commands
from backends.protocols.ea.theater import handlers
from backends.urls import EA_THEATER
from core.contracts.listeners import ENDPOINTS, rpc_token

router = APIRouter(
    tags=["EA Theater"],
    route_class=protected_route(
        rpc_token,
        max(
            ENDPOINTS[n].limit
            for n in ["Theater", "TheaterServer", "TheaterUDP", "TheaterServerUDP"]
        ),
    ),
)


COMMANDS = (
    handlers.ConnectHandler,
    handlers.DisconnectHandler,
    handlers.KeepAliveHandler,
    handlers.CreateGameHandler,
    handlers.GetGameDataHandler,
    handlers.UpdateGameHandler,
    handlers.EnterGameHandler,
    handlers.UpdatePlayerHandler,
    handlers.PlayerEnterHandler,
    handlers.PlayerLeaveHandler,
    handlers.EchoHandler,
    handlers.PingHandler,
    handlers.HandshakeHandler,
    handlers.UserHandler,
)
register_commands(router, EA_THEATER, COMMANDS)
