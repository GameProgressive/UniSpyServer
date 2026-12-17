from fastapi import APIRouter

from backends.library.abstractions.rest import limited_route, register_commands
from backends.protocols.sony_computer_entertainment.medius_lobby_server import handlers
from backends.urls import SCE_MLS
from core.contracts.listeners import ENDPOINTS

router = APIRouter(
    tags=["SCE MLS"],
    route_class=limited_route(max(ENDPOINTS[n].limit for n in ["MLS"])),
)


COMMANDS = (
    handlers.ConnectHandler,
    handlers.DisconnectHandler,
    handlers.KeepAliveHandler,
    handlers.AuthorizeHandler,
    handlers.EchoHandler,
    handlers.EndSessionHandler,
    handlers.LogoutHandler,
    handlers.ChatHandler,
    handlers.ListChannelsHandler,
    handlers.ListChannelsExtraHandler,
    handlers.JoinChannelHandler,
    handlers.ListPlayersHandler,
    handlers.ListPlayersExtraHandler,
    handlers.CreateGameHandler,
    handlers.JoinGameHandler,
    handlers.ReportGameHandler,
    handlers.ListGamesHandler,
    handlers.ListGamesExtraHandler,
    handlers.CreateClanHandler,
    handlers.GetMyClanHandler,
    handlers.GetClanHandler,
    handlers.GetPlayerHandler,
    handlers.ServerVersionHandler,
    handlers.LocationsHandler,
    handlers.GetPolicyHandler,
    handlers.FilterTextHandler,
    handlers.Directory8E01Handler,
    handlers.Directory9601Handler,
    handlers.Directory1101Handler,
    handlers.Directory0B04Handler,
    handlers.Directory5001Handler,
    handlers.Directory4E01Handler,
    handlers.DirectoryD601Handler,
    handlers.Directory0F04Handler,
    handlers.Directory6401Handler,
    handlers.Directory7A01Handler,
    handlers.Directory7E01Handler,
    handlers.Directory4C01Handler,
    handlers.DirectoryD201Handler,
    handlers.Directory0D04Handler,
    handlers.DirectoryF101Handler,
    handlers.Directory1204Handler,
)
register_commands(router, SCE_MLS, COMMANDS)
