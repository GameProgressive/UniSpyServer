from typing import Literal

from .commands import Command, Reply, identify_tcp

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


class ConnectRequest(Command):
    operation: Literal["Connect"]


class ConnectResult(Reply):
    operation: Literal["Connect"] = "Connect"


class DisconnectRequest(Command):
    operation: Literal["Disconnect"]


class DisconnectResult(Reply):
    operation: Literal["Disconnect"] = "Disconnect"


class KeepAliveRequest(Command):
    operation: Literal["KeepAlive"]


class KeepAliveResult(Reply):
    operation: Literal["KeepAlive"] = "KeepAlive"


class AuthorizeRequest(Command):
    operation: Literal["Authorize"]


class AuthorizeResult(Reply):
    operation: Literal["Authorize"] = "Authorize"


class EchoRequest(Command):
    operation: Literal["Echo"]


class EchoResult(Reply):
    operation: Literal["Echo"] = "Echo"


class EndSessionRequest(Command):
    operation: Literal["EndSession"]


class EndSessionResult(Reply):
    operation: Literal["EndSession"] = "EndSession"


class LogoutRequest(Command):
    operation: Literal["Logout"]


class LogoutResult(Reply):
    operation: Literal["Logout"] = "Logout"


class ChatRequest(Command):
    operation: Literal["Chat"]


class ChatResult(Reply):
    operation: Literal["Chat"] = "Chat"


class ListChannelsRequest(Command):
    operation: Literal["ListChannels"]


class ListChannelsResult(Reply):
    operation: Literal["ListChannels"] = "ListChannels"


class ListChannelsExtraRequest(Command):
    operation: Literal["ListChannelsExtra"]


class ListChannelsExtraResult(Reply):
    operation: Literal["ListChannelsExtra"] = "ListChannelsExtra"


class JoinChannelRequest(Command):
    operation: Literal["JoinChannel"]


class JoinChannelResult(Reply):
    operation: Literal["JoinChannel"] = "JoinChannel"


class ListPlayersRequest(Command):
    operation: Literal["ListPlayers"]


class ListPlayersResult(Reply):
    operation: Literal["ListPlayers"] = "ListPlayers"


class ListPlayersExtraRequest(Command):
    operation: Literal["ListPlayersExtra"]


class ListPlayersExtraResult(Reply):
    operation: Literal["ListPlayersExtra"] = "ListPlayersExtra"


class CreateGameRequest(Command):
    operation: Literal["CreateGame"]


class CreateGameResult(Reply):
    operation: Literal["CreateGame"] = "CreateGame"


class JoinGameRequest(Command):
    envelope_lookup: bool = False
    operation: Literal["JoinGame"]


class JoinGameResult(Reply):
    grant_envelope: str = ""
    operation: Literal["JoinGame"] = "JoinGame"


class ReportGameRequest(Command):
    operation: Literal["ReportGame"]


class ReportGameResult(Reply):
    operation: Literal["ReportGame"] = "ReportGame"


class ListGamesRequest(Command):
    operation: Literal["ListGames"]


class ListGamesResult(Reply):
    operation: Literal["ListGames"] = "ListGames"


class ListGamesExtraRequest(Command):
    operation: Literal["ListGamesExtra"]


class ListGamesExtraResult(Reply):
    operation: Literal["ListGamesExtra"] = "ListGamesExtra"


class CreateClanRequest(Command):
    operation: Literal["CreateClan"]


class CreateClanResult(Reply):
    operation: Literal["CreateClan"] = "CreateClan"


class GetMyClanRequest(Command):
    operation: Literal["GetMyClan"]


class GetMyClanResult(Reply):
    operation: Literal["GetMyClan"] = "GetMyClan"


class GetClanRequest(Command):
    operation: Literal["GetClan"]


class GetClanResult(Reply):
    operation: Literal["GetClan"] = "GetClan"


class GetPlayerRequest(Command):
    operation: Literal["GetPlayer"]


class GetPlayerResult(Reply):
    operation: Literal["GetPlayer"] = "GetPlayer"


class ServerVersionRequest(Command):
    operation: Literal["ServerVersion"]


class ServerVersionResult(Reply):
    operation: Literal["ServerVersion"] = "ServerVersion"


class LocationsRequest(Command):
    operation: Literal["Locations"]


class LocationsResult(Reply):
    operation: Literal["Locations"] = "Locations"


class GetPolicyRequest(Command):
    operation: Literal["GetPolicy"]


class GetPolicyResult(Reply):
    operation: Literal["GetPolicy"] = "GetPolicy"


class FilterTextRequest(Command):
    operation: Literal["FilterText"]


class FilterTextResult(Reply):
    operation: Literal["FilterText"] = "FilterText"


class Directory8E01Request(Command):
    operation: Literal["Directory8E01"]


class Directory8E01Result(Reply):
    operation: Literal["Directory8E01"] = "Directory8E01"


class Directory9601Request(Command):
    operation: Literal["Directory9601"]


class Directory9601Result(Reply):
    operation: Literal["Directory9601"] = "Directory9601"


class Directory1101Request(Command):
    operation: Literal["Directory1101"]


class Directory1101Result(Reply):
    operation: Literal["Directory1101"] = "Directory1101"


class Directory0B04Request(Command):
    operation: Literal["Directory0B04"]


class Directory0B04Result(Reply):
    operation: Literal["Directory0B04"] = "Directory0B04"


class Directory5001Request(Command):
    operation: Literal["Directory5001"]


class Directory5001Result(Reply):
    operation: Literal["Directory5001"] = "Directory5001"


class Directory4E01Request(Command):
    operation: Literal["Directory4E01"]


class Directory4E01Result(Reply):
    operation: Literal["Directory4E01"] = "Directory4E01"


class DirectoryD601Request(Command):
    operation: Literal["DirectoryD601"]


class DirectoryD601Result(Reply):
    operation: Literal["DirectoryD601"] = "DirectoryD601"


class Directory0F04Request(Command):
    operation: Literal["Directory0F04"]


class Directory0F04Result(Reply):
    operation: Literal["Directory0F04"] = "Directory0F04"


class Directory6401Request(Command):
    operation: Literal["Directory6401"]


class Directory6401Result(Reply):
    operation: Literal["Directory6401"] = "Directory6401"


class Directory7A01Request(Command):
    operation: Literal["Directory7A01"]


class Directory7A01Result(Reply):
    operation: Literal["Directory7A01"] = "Directory7A01"


class Directory7E01Request(Command):
    operation: Literal["Directory7E01"]


class Directory7E01Result(Reply):
    operation: Literal["Directory7E01"] = "Directory7E01"


class Directory4C01Request(Command):
    operation: Literal["Directory4C01"]


class Directory4C01Result(Reply):
    operation: Literal["Directory4C01"] = "Directory4C01"


class DirectoryD201Request(Command):
    operation: Literal["DirectoryD201"]


class DirectoryD201Result(Reply):
    operation: Literal["DirectoryD201"] = "DirectoryD201"


class Directory0D04Request(Command):
    operation: Literal["Directory0D04"]


class Directory0D04Result(Reply):
    operation: Literal["Directory0D04"] = "Directory0D04"


class DirectoryF101Request(Command):
    operation: Literal["DirectoryF101"]


class DirectoryF101Result(Reply):
    operation: Literal["DirectoryF101"] = "DirectoryF101"


class Directory1204Request(Command):
    operation: Literal["Directory1204"]


class Directory1204Result(Reply):
    operation: Literal["Directory1204"] = "Directory1204"


REQUESTS = {
    "Connect": ConnectRequest,
    "Disconnect": DisconnectRequest,
    "KeepAlive": KeepAliveRequest,
    "Authorize": AuthorizeRequest,
    "Echo": EchoRequest,
    "EndSession": EndSessionRequest,
    "Logout": LogoutRequest,
    "Chat": ChatRequest,
    "ListChannels": ListChannelsRequest,
    "ListChannelsExtra": ListChannelsExtraRequest,
    "JoinChannel": JoinChannelRequest,
    "ListPlayers": ListPlayersRequest,
    "ListPlayersExtra": ListPlayersExtraRequest,
    "CreateGame": CreateGameRequest,
    "JoinGame": JoinGameRequest,
    "ReportGame": ReportGameRequest,
    "ListGames": ListGamesRequest,
    "ListGamesExtra": ListGamesExtraRequest,
    "CreateClan": CreateClanRequest,
    "GetMyClan": GetMyClanRequest,
    "GetClan": GetClanRequest,
    "GetPlayer": GetPlayerRequest,
    "ServerVersion": ServerVersionRequest,
    "Locations": LocationsRequest,
    "GetPolicy": GetPolicyRequest,
    "FilterText": FilterTextRequest,
    "Directory8E01": Directory8E01Request,
    "Directory9601": Directory9601Request,
    "Directory1101": Directory1101Request,
    "Directory0B04": Directory0B04Request,
    "Directory5001": Directory5001Request,
    "Directory4E01": Directory4E01Request,
    "DirectoryD601": DirectoryD601Request,
    "Directory0F04": Directory0F04Request,
    "Directory6401": Directory6401Request,
    "Directory7A01": Directory7A01Request,
    "Directory7E01": Directory7E01Request,
    "Directory4C01": Directory4C01Request,
    "DirectoryD201": DirectoryD201Request,
    "Directory0D04": Directory0D04Request,
    "DirectoryF101": DirectoryF101Request,
    "Directory1204": Directory1204Request,
}
