from typing import Literal

from .commands import Command, Reply

ACTIONS = {
    ("acct", "NuGetEntitlements"): "GetEntitlements",
    ("acct", "NuGetEntitlementCount"): "GetEntitlementCount",
    ("fsys", "Hello"): "Hello",
    ("fsys", "Goodbye"): "Goodbye",
    ("fsys", "GetPingSites"): "GetPingSites",
    ("acct", "GetTelemetryToken"): "GetTelemetryToken",
    ("acct", "Login"): "Login",
    ("acct", "NuLogin"): "Login",
    ("acct", "GameSpyPreAuth"): "GameSpyPreAuth",
    ("acct", "GetSubAccounts"): "GetPersonas",
    ("acct", "NuGetPersonas"): "GetPersonas",
    ("acct", "LoginSubAccount"): "LoginPersona",
    ("acct", "NuLoginPersona"): "LoginPersona",
    ("acct", "GetAccount"): "GetAccount",
    ("acct", "NuEntitleGame"): "EntitleGame",
    ("acct", "NuEntitleUser"): "EntitleUser",
}


def identify(method: str, path: str, data: Command) -> str | None:
    f = data.frame
    if f is None:
        return {"OPEN": "Connect", "TICK": "KeepAlive", "CLOSE": "Disconnect"}.get(
            method
        )
    return ACTIONS.get((f.kind, f.get("TXN"))) if method == "TCP" else None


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


class GetEntitlementsRequest(Command):
    operation: Literal["GetEntitlements"]


class GetEntitlementsResult(Reply):
    operation: Literal["GetEntitlements"] = "GetEntitlements"


class GetEntitlementCountRequest(Command):
    operation: Literal["GetEntitlementCount"]


class GetEntitlementCountResult(Reply):
    operation: Literal["GetEntitlementCount"] = "GetEntitlementCount"


class HelloRequest(Command):
    operation: Literal["Hello"]


class HelloResult(Reply):
    operation: Literal["Hello"] = "Hello"


class GoodbyeRequest(Command):
    operation: Literal["Goodbye"]


class GoodbyeResult(Reply):
    operation: Literal["Goodbye"] = "Goodbye"


class GetPingSitesRequest(Command):
    operation: Literal["GetPingSites"]


class GetPingSitesResult(Reply):
    operation: Literal["GetPingSites"] = "GetPingSites"


class GetTelemetryTokenRequest(Command):
    operation: Literal["GetTelemetryToken"]


class GetTelemetryTokenResult(Reply):
    operation: Literal["GetTelemetryToken"] = "GetTelemetryToken"


class LoginRequest(Command):
    issued_token: str = ""
    envelope_lookup: bool = False
    operation: Literal["Login"]


class LoginResult(Reply):
    grant_envelope: str = ""
    operation: Literal["Login"] = "Login"


class GameSpyPreAuthRequest(Command):
    issued_token: str = ""
    partner_grant: str = ""
    operation: Literal["GameSpyPreAuth"]


class GameSpyPreAuthResult(Reply):
    operation: Literal["GameSpyPreAuth"] = "GameSpyPreAuth"


class GetPersonasRequest(Command):
    operation: Literal["GetPersonas"]


class GetPersonasResult(Reply):
    operation: Literal["GetPersonas"] = "GetPersonas"


class LoginPersonaRequest(Command):
    operation: Literal["LoginPersona"]


class LoginPersonaResult(Reply):
    operation: Literal["LoginPersona"] = "LoginPersona"


class GetAccountRequest(Command):
    operation: Literal["GetAccount"]


class GetAccountResult(Reply):
    operation: Literal["GetAccount"] = "GetAccount"


class EntitleGameRequest(Command):
    operation: Literal["EntitleGame"]


class EntitleGameResult(Reply):
    operation: Literal["EntitleGame"] = "EntitleGame"


class EntitleUserRequest(Command):
    operation: Literal["EntitleUser"]


class EntitleUserResult(Reply):
    operation: Literal["EntitleUser"] = "EntitleUser"


REQUESTS = {
    "Connect": ConnectRequest,
    "Disconnect": DisconnectRequest,
    "KeepAlive": KeepAliveRequest,
    "GetEntitlements": GetEntitlementsRequest,
    "GetEntitlementCount": GetEntitlementCountRequest,
    "Hello": HelloRequest,
    "Goodbye": GoodbyeRequest,
    "GetPingSites": GetPingSitesRequest,
    "GetTelemetryToken": GetTelemetryTokenRequest,
    "Login": LoginRequest,
    "GameSpyPreAuth": GameSpyPreAuthRequest,
    "GetPersonas": GetPersonasRequest,
    "LoginPersona": LoginPersonaRequest,
    "GetAccount": GetAccountRequest,
    "EntitleGame": EntitleGameRequest,
    "EntitleUser": EntitleUserRequest,
}
