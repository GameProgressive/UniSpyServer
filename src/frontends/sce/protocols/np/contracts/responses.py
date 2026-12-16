from ..abstractions.contracts import ResponseBase
from . import results


class ConnectResponse(ResponseBase):
    model = results.ConnectResult


class DisconnectResponse(ResponseBase):
    model = results.DisconnectResult


class KeepAliveResponse(ResponseBase):
    model = results.KeepAliveResult


class BindAddressResponse(ResponseBase):
    model = results.BindAddressResult


class LogoutResponse(ResponseBase):
    model = results.LogoutResult


class LoginResponse(ResponseBase):
    model = results.LoginResult


class CreateAccountResponse(ResponseBase):
    model = results.CreateAccountResult


class AddFriendResponse(ResponseBase):
    model = results.AddFriendResult


class RemoveFriendResponse(ResponseBase):
    model = results.RemoveFriendResult


class BlockUserResponse(ResponseBase):
    model = results.BlockUserResult


class UnblockUserResponse(ResponseBase):
    model = results.UnblockUserResult


class ListServersResponse(ResponseBase):
    model = results.ListServersResult


class ListWorldsResponse(ResponseBase):
    model = results.ListWorldsResult


class GetPeerAddressResponse(ResponseBase):
    model = results.GetPeerAddressResult


class GetTicketResponse(ResponseBase):
    model = results.GetTicketResult


class UnsupportedResponse(ResponseBase):
    model = results.UnsupportedResult


class InvalidResponse(ResponseBase):
    model = results.InvalidResult
