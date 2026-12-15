from typing import Literal

from .commands import Command, Reply

ACTIONS = {
    "CGAM": "CreateGame",
    "GDAT": "GetGameData",
    "UGAM": "UpdateGame",
    "EGAM": "EnterGame",
    "UPLA": "UpdatePlayer",
    "PENT": "PlayerEnter",
    "PLVT": "PlayerLeave",
    "ECHO": "Echo",
    "PING": "Ping",
    "CONN": "Handshake",
    "USER": "User",
}


def identify(method: str, path: str, data: Command) -> str | None:
    f = data.frame
    if f is None:
        return {"OPEN": "Connect", "TICK": "KeepAlive", "CLOSE": "Disconnect"}.get(
            method
        )

    if method == "UDP" and f.kind not in {"ECHO", "PING"}:
        return None
    if method == "TCP" and f.kind == "ECHO":
        return None
    return ACTIONS.get(f.kind) if method in {"TCP", "UDP"} else None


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


class CreateGameRequest(Command):
    operation: Literal["CreateGame"]


class CreateGameResult(Reply):
    operation: Literal["CreateGame"] = "CreateGame"


class GetGameDataRequest(Command):
    operation: Literal["GetGameData"]


class GetGameDataResult(Reply):
    operation: Literal["GetGameData"] = "GetGameData"


class UpdateGameRequest(Command):
    operation: Literal["UpdateGame"]


class UpdateGameResult(Reply):
    operation: Literal["UpdateGame"] = "UpdateGame"


class EnterGameRequest(Command):
    operation: Literal["EnterGame"]


class EnterGameResult(Reply):
    operation: Literal["EnterGame"] = "EnterGame"


class UpdatePlayerRequest(Command):
    operation: Literal["UpdatePlayer"]


class UpdatePlayerResult(Reply):
    operation: Literal["UpdatePlayer"] = "UpdatePlayer"


class PlayerEnterRequest(Command):
    operation: Literal["PlayerEnter"]


class PlayerEnterResult(Reply):
    operation: Literal["PlayerEnter"] = "PlayerEnter"


class PlayerLeaveRequest(Command):
    operation: Literal["PlayerLeave"]


class PlayerLeaveResult(Reply):
    operation: Literal["PlayerLeave"] = "PlayerLeave"


class EchoRequest(Command):
    operation: Literal["Echo"]


class EchoResult(Reply):
    operation: Literal["Echo"] = "Echo"


class PingRequest(Command):
    operation: Literal["Ping"]


class PingResult(Reply):
    operation: Literal["Ping"] = "Ping"


class HandshakeRequest(Command):
    operation: Literal["Handshake"]


class HandshakeResult(Reply):
    operation: Literal["Handshake"] = "Handshake"


class UserRequest(Command):
    operation: Literal["User"]


class UserResult(Reply):
    operation: Literal["User"] = "User"


REQUESTS = {
    "Connect": ConnectRequest,
    "Disconnect": DisconnectRequest,
    "KeepAlive": KeepAliveRequest,
    "CreateGame": CreateGameRequest,
    "GetGameData": GetGameDataRequest,
    "UpdateGame": UpdateGameRequest,
    "EnterGame": EnterGameRequest,
    "UpdatePlayer": UpdatePlayerRequest,
    "PlayerEnter": PlayerEnterRequest,
    "PlayerLeave": PlayerLeaveRequest,
    "Echo": EchoRequest,
    "Ping": PingRequest,
    "Handshake": HandshakeRequest,
    "User": UserRequest,
}
