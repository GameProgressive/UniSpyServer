from fastapi import APIRouter

from backends.library.abstractions.rest import limited_route, register_commands
from backends.protocols.electronic_arts.theater import handlers
from backends.urls import EA_THEATER
from core.contracts.listeners import ENDPOINTS

router = APIRouter(
    tags=["EA Theater"],
    route_class=limited_route(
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
