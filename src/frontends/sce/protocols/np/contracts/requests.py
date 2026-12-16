import core.contracts.sce.np_commands as fnt

from ..abstractions.contracts import RequestBase


class ConnectRequest(RequestBase):
    model = fnt.ConnectRequest


class DisconnectRequest(RequestBase):
    model = fnt.DisconnectRequest


class KeepAliveRequest(RequestBase):
    model = fnt.KeepAliveRequest


class BindAddressRequest(RequestBase):
    model = fnt.BindAddressRequest


class LogoutRequest(RequestBase):
    model = fnt.LogoutRequest


class LoginRequest(RequestBase):
    model = fnt.LoginRequest


class CreateAccountRequest(RequestBase):
    model = fnt.CreateAccountRequest


class AddFriendRequest(RequestBase):
    model = fnt.AddFriendRequest


class RemoveFriendRequest(RequestBase):
    model = fnt.RemoveFriendRequest


class BlockUserRequest(RequestBase):
    model = fnt.BlockUserRequest


class UnblockUserRequest(RequestBase):
    model = fnt.UnblockUserRequest


class ListServersRequest(RequestBase):
    model = fnt.ListServersRequest


class ListWorldsRequest(RequestBase):
    model = fnt.ListWorldsRequest


class GetPeerAddressRequest(RequestBase):
    model = fnt.GetPeerAddressRequest


class GetTicketRequest(RequestBase):
    model = fnt.GetTicketRequest


class UnsupportedRequest(RequestBase):
    model = fnt.UnsupportedRequest


class InvalidRequest(RequestBase):
    model = fnt.InvalidRequest
