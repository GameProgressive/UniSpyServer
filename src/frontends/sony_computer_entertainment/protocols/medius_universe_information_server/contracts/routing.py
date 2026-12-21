import re

from core.contracts.sony_computer_entertainment.medius_universe_information_server_commands import (
    Command,
)
from frontends.sony_computer_entertainment.library.medius.routing import identify_tcp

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
