from typing import Literal

from pydantic import BaseModel, Field

from .commands import Reply


class Command(BaseModel):
    operation: str
    game_id: int = Field(default=0, ge=0, lt=2**63)
    player_id: str = ""
    attributes: dict[str, str] = Field(default_factory=dict)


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
