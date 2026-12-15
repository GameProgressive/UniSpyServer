import re
from typing import Literal

from .commands import Command, Reply, identify_tcp

HTTP_PATHS = {
    "/accounts/([0-9]+)/stats": "GetStats",
    "/accounts/([0-9]+)": "GetAccount",
    "/accounts/by-name/([^/]+)": "FindAccount",
    "/leaderboards/players(?:/around/([0-9]+))?": "GetLeaderboard",
    "/clans/([0-9]+)": "GetClan",
    "/clans/([0-9]+)/members": "GetClanMembers",
    "/announcements": "Announcements",
    "/universe/status": "UniverseStatus",
}

ACTIONS = {51201: "GetUniverseInformation"}
TAGS = {5: "Echo", 0: "Authorize"}


def identify(method: str, path: str, data: Command) -> str | None:

    if method in {"POST", "GET", "HEAD", "PUT", "DELETE", "OPTIONS", "PATCH"}:
        for pattern, action in HTTP_PATHS.items():
            if re.fullmatch(pattern, path):
                return (
                    "UpdateStats"
                    if action == "GetStats" and method == "POST"
                    else action
                )
        return "UnknownResource"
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


class GetUniverseInformationRequest(Command):
    operation: Literal["GetUniverseInformation"]


class GetUniverseInformationResult(Reply):
    operation: Literal["GetUniverseInformation"] = "GetUniverseInformation"


class GetStatsRequest(Command):
    operation: Literal["GetStats"]


class GetStatsResult(Reply):
    operation: Literal["GetStats"] = "GetStats"


class UpdateStatsRequest(Command):
    operation: Literal["UpdateStats"]


class UpdateStatsResult(Reply):
    operation: Literal["UpdateStats"] = "UpdateStats"


class GetAccountRequest(Command):
    operation: Literal["GetAccount"]


class GetAccountResult(Reply):
    operation: Literal["GetAccount"] = "GetAccount"


class FindAccountRequest(Command):
    operation: Literal["FindAccount"]


class FindAccountResult(Reply):
    operation: Literal["FindAccount"] = "FindAccount"


class GetLeaderboardRequest(Command):
    operation: Literal["GetLeaderboard"]


class GetLeaderboardResult(Reply):
    operation: Literal["GetLeaderboard"] = "GetLeaderboard"


class GetClanRequest(Command):
    operation: Literal["GetClan"]


class GetClanResult(Reply):
    operation: Literal["GetClan"] = "GetClan"


class GetClanMembersRequest(Command):
    operation: Literal["GetClanMembers"]


class GetClanMembersResult(Reply):
    operation: Literal["GetClanMembers"] = "GetClanMembers"


class AnnouncementsRequest(Command):
    operation: Literal["Announcements"]


class AnnouncementsResult(Reply):
    operation: Literal["Announcements"] = "Announcements"


class UniverseStatusRequest(Command):
    operation: Literal["UniverseStatus"]


class UniverseStatusResult(Reply):
    operation: Literal["UniverseStatus"] = "UniverseStatus"


class UnknownResourceRequest(Command):
    operation: Literal["UnknownResource"]


class UnknownResourceResult(Reply):
    operation: Literal["UnknownResource"] = "UnknownResource"


REQUESTS = {
    "Connect": ConnectRequest,
    "Disconnect": DisconnectRequest,
    "KeepAlive": KeepAliveRequest,
    "Authorize": AuthorizeRequest,
    "Echo": EchoRequest,
    "GetUniverseInformation": GetUniverseInformationRequest,
    "GetStats": GetStatsRequest,
    "UpdateStats": UpdateStatsRequest,
    "GetAccount": GetAccountRequest,
    "FindAccount": FindAccountRequest,
    "GetLeaderboard": GetLeaderboardRequest,
    "GetClan": GetClanRequest,
    "GetClanMembers": GetClanMembersRequest,
    "Announcements": AnnouncementsRequest,
    "UniverseStatus": UniverseStatusRequest,
    "UnknownResource": UnknownResourceRequest,
}
