from typing import Literal

from pydantic import Field

from core.contracts.gateway import GatewayResultBase, Message

from .np import MAX_PAYLOAD


class Command(Message):
    grant_envelope: str = ""
    contact_budget: int | None = Field(default=None, ge=0)
    contact_cost: int | None = Field(default=None, gt=0)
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
    command: Literal["requested", "accepted", "removed", "presence"]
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
    contact_budget: int | None = Field(default=None, ge=0)
    contact_cost: int | None = Field(default=None, gt=0)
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
