from backends.library.abstractions.contracts import DataResponse
from core.contracts.sony_computer_entertainment import np_commands as api


class ConnectResponse(DataResponse):
    result: api.ConnectResult


class DisconnectResponse(DataResponse):
    result: api.DisconnectResult


class KeepAliveResponse(DataResponse):
    result: api.KeepAliveResult


class BindAddressResponse(DataResponse):
    result: api.BindAddressResult


class LogoutResponse(DataResponse):
    result: api.LogoutResult


class LoginResponse(DataResponse):
    result: api.LoginResult


class CreateAccountResponse(DataResponse):
    result: api.CreateAccountResult


class AddFriendResponse(DataResponse):
    result: api.AddFriendResult


class RemoveFriendResponse(DataResponse):
    result: api.RemoveFriendResult


class BlockUserResponse(DataResponse):
    result: api.BlockUserResult


class UnblockUserResponse(DataResponse):
    result: api.UnblockUserResult


class ListServersResponse(DataResponse):
    result: api.ListServersResult


class ListWorldsResponse(DataResponse):
    result: api.ListWorldsResult


class GetPeerAddressResponse(DataResponse):
    result: api.GetPeerAddressResult


class GetTicketResponse(DataResponse):
    result: api.GetTicketResult


class UnsupportedResponse(DataResponse):
    result: api.UnsupportedResult


class InvalidResponse(DataResponse):
    result: api.InvalidResult
