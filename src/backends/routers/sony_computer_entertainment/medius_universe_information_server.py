from fastapi import APIRouter

from backends.library.abstractions.rest import limited_route, register_commands
from backends.protocols.sony_computer_entertainment.medius_universe_information_server import (
    handlers,
)
from backends.urls import SCE_MUIS
from core.contracts.listeners import ENDPOINTS

router = APIRouter(
    tags=["SCE MUIS"],
    route_class=limited_route(max(ENDPOINTS[n].limit for n in ["MUIS", "MUISApi"])),
)


COMMANDS = (
    handlers.ConnectHandler,
    handlers.DisconnectHandler,
    handlers.KeepAliveHandler,
    handlers.AuthorizeHandler,
    handlers.EchoHandler,
    handlers.GetUniverseInformationHandler,
    handlers.GetStatsHandler,
    handlers.UpdateStatsHandler,
    handlers.GetAccountHandler,
    handlers.FindAccountHandler,
    handlers.GetLeaderboardHandler,
    handlers.GetClanHandler,
    handlers.GetClanMembersHandler,
    handlers.AnnouncementsHandler,
    handlers.UniverseStatusHandler,
    handlers.UnknownResourceHandler,
)
register_commands(router, SCE_MUIS, COMMANDS)
