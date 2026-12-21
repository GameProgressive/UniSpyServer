from frontends.library.passwords import enroll, lookup, unlock

from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class ConnectHandler(CmdHandlerBase):
    _request: requests.ConnectRequest
    _response: responses.ConnectResponse
    _result: results.ConnectResult


class DisconnectHandler(CmdHandlerBase):
    _request: requests.DisconnectRequest
    _response: responses.DisconnectResponse
    _result: results.DisconnectResult


class KeepAliveHandler(CmdHandlerBase):
    _request: requests.KeepAliveRequest
    _response: responses.KeepAliveResponse
    _result: results.KeepAliveResult


class BindAddressHandler(CmdHandlerBase):
    _request: requests.BindAddressRequest
    _response: responses.BindAddressResponse
    _result: results.BindAddressResult


class LogoutHandler(CmdHandlerBase):
    _request: requests.LogoutRequest
    _response: responses.LogoutResponse
    _result: results.LogoutResult


class LoginHandler(CmdHandlerBase):
    _request: requests.LoginRequest
    _response: responses.LoginResponse
    _result: results.LoginResult

    def _data_operate(self):
        values = self.fields["values"]
        if len(values) == 3:
            raw, values[1] = values[1], ""
            values[1] = unlock("np", raw.encode(), lookup(self))
        super()._data_operate()


class CreateAccountHandler(CmdHandlerBase):
    _request: requests.CreateAccountRequest
    _response: responses.CreateAccountResponse
    _result: results.CreateAccountResult

    def _data_operate(self):
        values = self.fields["values"]
        if len(values) == 5:
            import re

            from core.contracts.sony_computer_entertainment.np import MAX_PAYLOAD

            name, raw, online, avatar, email = values
            values[1] = ""
            budget = MAX_PAYLOAD - len(online.encode()) - len(avatar.encode()) - 27
            if (
                re.fullmatch("[a-zA-Z0-9_-]{3,16}", name)
                and 3 <= len(online.encode()) <= 16
                and all(c.isalpha() or c in "-_0123456789" for c in online)
                and budget >= 0
                and len(email.strip().encode()) <= 320
            ):
                self.fields.update(
                    contact_budget=budget, contact_cost=len(name.encode()) + 2
                )
                values[1], self.fields["grant_envelope"] = enroll("np", raw.encode())
        super()._data_operate()


class AddFriendHandler(CmdHandlerBase):
    _request: requests.AddFriendRequest
    _response: responses.AddFriendResponse
    _result: results.AddFriendResult


class RemoveFriendHandler(CmdHandlerBase):
    _request: requests.RemoveFriendRequest
    _response: responses.RemoveFriendResponse
    _result: results.RemoveFriendResult


class BlockUserHandler(CmdHandlerBase):
    _request: requests.BlockUserRequest
    _response: responses.BlockUserResponse
    _result: results.BlockUserResult


class UnblockUserHandler(CmdHandlerBase):
    _request: requests.UnblockUserRequest
    _response: responses.UnblockUserResponse
    _result: results.UnblockUserResult


class ListServersHandler(CmdHandlerBase):
    _request: requests.ListServersRequest
    _response: responses.ListServersResponse
    _result: results.ListServersResult


class ListWorldsHandler(CmdHandlerBase):
    _request: requests.ListWorldsRequest
    _response: responses.ListWorldsResponse
    _result: results.ListWorldsResult


class GetPeerAddressHandler(CmdHandlerBase):
    _request: requests.GetPeerAddressRequest
    _response: responses.GetPeerAddressResponse
    _result: results.GetPeerAddressResult


class GetTicketHandler(CmdHandlerBase):
    _request: requests.GetTicketRequest
    _response: responses.GetTicketResponse
    _result: results.GetTicketResult


class UnsupportedHandler(CmdHandlerBase):
    _request: requests.UnsupportedRequest
    _response: responses.UnsupportedResponse
    _result: results.UnsupportedResult


class InvalidHandler(CmdHandlerBase):
    _request: requests.InvalidRequest
    _response: responses.InvalidResponse
    _result: results.InvalidResult
