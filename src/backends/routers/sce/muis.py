from fastapi import APIRouter

from backends.library.abstractions.rpc import protected_route, register_commands
from backends.protocols.sce.muis import handlers
from backends.urls import SCE_MUIS
from core.contracts.listeners import ENDPOINTS, rpc_token

router = APIRouter(
    tags=["SCE MUIS"],
    route_class=protected_route(
        rpc_token, max(ENDPOINTS[n].limit for n in ["MUIS", "MUISApi"])
    ),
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
