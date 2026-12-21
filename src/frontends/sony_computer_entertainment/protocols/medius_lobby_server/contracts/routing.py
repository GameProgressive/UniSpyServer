from core.contracts.sony_computer_entertainment.medius_lobby_server_commands import (
    Command,
)
from frontends.sony_computer_entertainment.library.medius.routing import identify_tcp

ACTIONS = {
    1281: "EndSession",
    5377: "Logout",
    15105: "Chat",
    11009: "ListChannels",
    5380: "ListChannelsExtra",
    9473: "JoinChannel",
    11521: "ListPlayers",
    56321: "ListPlayersExtra",
    62465: "CreateGame",
    62209: "JoinGame",
    1: "ReportGame",
    10497: "ListGames",
    59905: "ListGamesExtra",
    21505: "CreateClan",
    31745: "GetMyClan",
    55809: "GetClan",
    12545: "GetPlayer",
    34305: "ServerVersion",
    35841: "Locations",
    18177: "GetPolicy",
    38913: "FilterText",
    36353: "Directory8E01",
    38401: "Directory9601",
    4353: "Directory1101",
    2820: "Directory0B04",
    20481: "Directory5001",
    19969: "Directory4E01",
    54785: "DirectoryD601",
    3844: "Directory0F04",
    25601: "Directory6401",
    31233: "Directory7A01",
    32257: "Directory7E01",
    19457: "Directory4C01",
    53761: "DirectoryD201",
    3332: "Directory0D04",
    61697: "DirectoryF101",
    4612: "Directory1204",
}
TAGS = {5: "Echo", 0: "Authorize"}


def identify(method: str, path: str, data: Command) -> str | None:
    return identify_tcp(method, data, ACTIONS, TAGS)
