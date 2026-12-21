from core.contracts.sony_computer_entertainment.medius_authentication_server_commands import (
    Command,
)
from frontends.sony_computer_entertainment.library.medius.routing import identify_tcp

ACTIONS = {
    769: "BeginSession",
    41729: "ConfirmSession",
    34305: "ServerVersion",
    6913: "GetMyAddress",
    2305: "CreateAccount",
    1793: "Login",
    5377: "Logout",
    1281: "EndSession",
}
TAGS = {5: "Echo", 0: "Authorize"}


def identify(method: str, path: str, data: Command) -> str | None:
    return identify_tcp(method, data, ACTIONS, TAGS)
