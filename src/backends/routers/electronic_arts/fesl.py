from fastapi import APIRouter

from backends.library.abstractions.rest import limited_route, register_commands
from backends.protocols.electronic_arts.fesl import handlers
from backends.urls import EA_FESL
from core.contracts.listeners import ENDPOINTS

router = APIRouter(
    tags=["EA FESL"],
    route_class=limited_route(max(ENDPOINTS[n].limit for n in ["FESL", "FESLServer"])),
)


COMMANDS = (
    handlers.ConnectHandler,
    handlers.DisconnectHandler,
    handlers.KeepAliveHandler,
    handlers.GetEntitlementsHandler,
    handlers.GetEntitlementCountHandler,
    handlers.HelloHandler,
    handlers.GoodbyeHandler,
    handlers.GetPingSitesHandler,
    handlers.GetTelemetryTokenHandler,
    handlers.LoginHandler,
    handlers.GameSpyPreAuthHandler,
    handlers.GetPersonasHandler,
    handlers.LoginPersonaHandler,
    handlers.GetAccountHandler,
    handlers.EntitleGameHandler,
    handlers.EntitleUserHandler,
)
register_commands(router, EA_FESL, COMMANDS)
