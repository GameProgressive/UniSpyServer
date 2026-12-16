from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class ConnectHandler(CmdHandlerBase):
    request_type = requests.ConnectRequest
    response_type = responses.ConnectResponse
    _result: results.ConnectResult


class DisconnectHandler(CmdHandlerBase):
    request_type = requests.DisconnectRequest
    response_type = responses.DisconnectResponse
    _result: results.DisconnectResult


class KeepAliveHandler(CmdHandlerBase):
    request_type = requests.KeepAliveRequest
    response_type = responses.KeepAliveResponse
    _result: results.KeepAliveResult


class BindAddressHandler(CmdHandlerBase):
    request_type = requests.BindAddressRequest
    response_type = responses.BindAddressResponse
    _result: results.BindAddressResult


class LogoutHandler(CmdHandlerBase):
    request_type = requests.LogoutRequest
    response_type = responses.LogoutResponse
    _result: results.LogoutResult


class LoginHandler(CmdHandlerBase):
    request_type = requests.LoginRequest
    response_type = responses.LoginResponse
    _result: results.LoginResult


class CreateAccountHandler(CmdHandlerBase):
    request_type = requests.CreateAccountRequest
    response_type = responses.CreateAccountResponse
    _result: results.CreateAccountResult


class AddFriendHandler(CmdHandlerBase):
    request_type = requests.AddFriendRequest
    response_type = responses.AddFriendResponse
    _result: results.AddFriendResult


class RemoveFriendHandler(CmdHandlerBase):
    request_type = requests.RemoveFriendRequest
    response_type = responses.RemoveFriendResponse
    _result: results.RemoveFriendResult


class BlockUserHandler(CmdHandlerBase):
    request_type = requests.BlockUserRequest
    response_type = responses.BlockUserResponse
    _result: results.BlockUserResult


class UnblockUserHandler(CmdHandlerBase):
    request_type = requests.UnblockUserRequest
    response_type = responses.UnblockUserResponse
    _result: results.UnblockUserResult


class ListServersHandler(CmdHandlerBase):
    request_type = requests.ListServersRequest
    response_type = responses.ListServersResponse
    _result: results.ListServersResult


class ListWorldsHandler(CmdHandlerBase):
    request_type = requests.ListWorldsRequest
    response_type = responses.ListWorldsResponse
    _result: results.ListWorldsResult


class GetPeerAddressHandler(CmdHandlerBase):
    request_type = requests.GetPeerAddressRequest
    response_type = responses.GetPeerAddressResponse
    _result: results.GetPeerAddressResult


class GetTicketHandler(CmdHandlerBase):
    request_type = requests.GetTicketRequest
    response_type = responses.GetTicketResponse
    _result: results.GetTicketResult


class UnsupportedHandler(CmdHandlerBase):
    request_type = requests.UnsupportedRequest
    response_type = responses.UnsupportedResponse
    _result: results.UnsupportedResult


class InvalidHandler(CmdHandlerBase):
    request_type = requests.InvalidRequest
    response_type = responses.InvalidResponse
    _result: results.InvalidResult
