from typing import Literal

from .commands import Command, Reply, identify_tcp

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


class BeginSessionRequest(Command):
    operation: Literal["BeginSession"]


class BeginSessionResult(Reply):
    operation: Literal["BeginSession"] = "BeginSession"


class ConfirmSessionRequest(Command):
    operation: Literal["ConfirmSession"]


class ConfirmSessionResult(Reply):
    operation: Literal["ConfirmSession"] = "ConfirmSession"


class ServerVersionRequest(Command):
    operation: Literal["ServerVersion"]


class ServerVersionResult(Reply):
    operation: Literal["ServerVersion"] = "ServerVersion"


class GetMyAddressRequest(Command):
    operation: Literal["GetMyAddress"]


class GetMyAddressResult(Reply):
    operation: Literal["GetMyAddress"] = "GetMyAddress"


class CreateAccountRequest(Command):
    operation: Literal["CreateAccount"]


class CreateAccountResult(Reply):
    operation: Literal["CreateAccount"] = "CreateAccount"


class LoginRequest(Command):
    envelope_lookup: bool = False
    operation: Literal["Login"]


class LoginResult(Reply):
    grant_envelope: str = ""
    operation: Literal["Login"] = "Login"


class LogoutRequest(Command):
    operation: Literal["Logout"]


class LogoutResult(Reply):
    operation: Literal["Logout"] = "Logout"


class EndSessionRequest(Command):
    operation: Literal["EndSession"]


class EndSessionResult(Reply):
    operation: Literal["EndSession"] = "EndSession"


REQUESTS = {
    "Connect": ConnectRequest,
    "Disconnect": DisconnectRequest,
    "KeepAlive": KeepAliveRequest,
    "Authorize": AuthorizeRequest,
    "Echo": EchoRequest,
    "BeginSession": BeginSessionRequest,
    "ConfirmSession": ConfirmSessionRequest,
    "ServerVersion": ServerVersionRequest,
    "GetMyAddress": GetMyAddressRequest,
    "CreateAccount": CreateAccountRequest,
    "Login": LoginRequest,
    "Logout": LogoutRequest,
    "EndSession": EndSessionRequest,
}
