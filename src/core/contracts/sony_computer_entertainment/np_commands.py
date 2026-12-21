from typing import Literal

from pydantic import Field

from core.contracts.gateway import Message, GatewayResultBase

from .np import MAX_PAYLOAD

ACTIONS = {
    0: "Login",
    1: "Logout",
    2: "CreateAccount",
    4: "AddFriend",
    5: "RemoveFriend",
    6: "BlockUser",
    7: "UnblockUser",
    8: "ListServers",
    9: "ListWorlds",
    21: "GetPeerAddress",
    22: "GetTicket",
}


class Command(Message):
    grant_envelope: str = ""
    operation: str
    code: int | None = Field(default=None, ge=0, le=65535)
    values: list[str] = Field(default_factory=list, repr=False, max_length=5)
    malformed: bool = False
    communication_id: str = ""
    target: int | None = None
    uid: int | None = None
    service: bytes = b""
    cookie: bytes = Field(default=b"", repr=False, max_length=MAX_PAYLOAD)


class Event(Message):
    command: int
    name: str
    online: bool
    connection_id: str = ""


class Reply(GatewayResultBase):
    events: list[Event] = Field(default_factory=list, max_length=4096)

    result_code: int = 0
    account: tuple[str, str, int] | None = None
    contacts: list[list[tuple[str, bool]]] = Field(default_factory=list)
    ids: list[int] = Field(default_factory=list)
    endpoint: tuple[str, int] | None = None
    ticket_owner: tuple[int, str, int] | None = None


def identify(method: str, path: str, data: Command) -> str | None:
    if method == "TCP" and data.code is not None:
        return ACTIONS.get(
            data.code,
            "Unsupported" if 10 <= data.code <= 20 or data.code == 23 else "Invalid",
        )
    if data.code is not None:
        return None
    if method == "UDP":
        return "BindAddress"
    if data.values or data.service or data.cookie or data.uid is not None:
        return None
    return {"OPEN": "Connect", "CLOSE": "Disconnect", "TICK": "KeepAlive"}.get(method)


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


class BindAddressRequest(Command):
    operation: Literal["BindAddress"]


class BindAddressResult(Reply):
    operation: Literal["BindAddress"] = "BindAddress"


class LogoutRequest(Command):
    operation: Literal["Logout"]


class LogoutResult(Reply):
    operation: Literal["Logout"] = "Logout"


class LoginRequest(Command):
    envelope_lookup: bool = False
    operation: Literal["Login"]


class LoginResult(Reply):
    grant_envelope: str = ""
    operation: Literal["Login"] = "Login"


class CreateAccountRequest(Command):
    operation: Literal["CreateAccount"]


class CreateAccountResult(Reply):
    operation: Literal["CreateAccount"] = "CreateAccount"


class AddFriendRequest(Command):
    operation: Literal["AddFriend"]


class AddFriendResult(Reply):
    operation: Literal["AddFriend"] = "AddFriend"


class RemoveFriendRequest(Command):
    operation: Literal["RemoveFriend"]


class RemoveFriendResult(Reply):
    operation: Literal["RemoveFriend"] = "RemoveFriend"


class BlockUserRequest(Command):
    operation: Literal["BlockUser"]


class BlockUserResult(Reply):
    operation: Literal["BlockUser"] = "BlockUser"


class UnblockUserRequest(Command):
    operation: Literal["UnblockUser"]


class UnblockUserResult(Reply):
    operation: Literal["UnblockUser"] = "UnblockUser"


class ListServersRequest(Command):
    operation: Literal["ListServers"]


class ListServersResult(Reply):
    operation: Literal["ListServers"] = "ListServers"


class ListWorldsRequest(Command):
    operation: Literal["ListWorlds"]


class ListWorldsResult(Reply):
    operation: Literal["ListWorlds"] = "ListWorlds"


class GetPeerAddressRequest(Command):
    operation: Literal["GetPeerAddress"]


class GetPeerAddressResult(Reply):
    operation: Literal["GetPeerAddress"] = "GetPeerAddress"


class GetTicketRequest(Command):
    operation: Literal["GetTicket"]


class GetTicketResult(Reply):
    operation: Literal["GetTicket"] = "GetTicket"


class UnsupportedRequest(Command):
    operation: Literal["Unsupported"]


class UnsupportedResult(Reply):
    operation: Literal["Unsupported"] = "Unsupported"


class InvalidRequest(Command):
    operation: Literal["Invalid"]


class InvalidResult(Reply):
    operation: Literal["Invalid"] = "Invalid"


REQUESTS = {
    "Connect": ConnectRequest,
    "Disconnect": DisconnectRequest,
    "KeepAlive": KeepAliveRequest,
    "BindAddress": BindAddressRequest,
    "Logout": LogoutRequest,
    "Login": LoginRequest,
    "CreateAccount": CreateAccountRequest,
    "AddFriend": AddFriendRequest,
    "RemoveFriend": RemoveFriendRequest,
    "BlockUser": BlockUserRequest,
    "UnblockUser": UnblockUserRequest,
    "ListServers": ListServersRequest,
    "ListWorlds": ListWorldsRequest,
    "GetPeerAddress": GetPeerAddressRequest,
    "GetTicket": GetTicketRequest,
    "Unsupported": UnsupportedRequest,
    "Invalid": InvalidRequest,
}
