from ..abstractions.contracts import ResponseBase
from . import results


class ConnectResponse(ResponseBase):
    _result: results.ConnectResult

    def __init__(self, result: results.ConnectResult) -> None:
        assert isinstance(result, results.ConnectResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class DisconnectResponse(ResponseBase):
    _result: results.DisconnectResult

    def __init__(self, result: results.DisconnectResult) -> None:
        assert isinstance(result, results.DisconnectResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class KeepAliveResponse(ResponseBase):
    _result: results.KeepAliveResult

    def __init__(self, result: results.KeepAliveResult) -> None:
        assert isinstance(result, results.KeepAliveResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class BindAddressResponse(ResponseBase):
    _result: results.BindAddressResult

    def __init__(self, result: results.BindAddressResult) -> None:
        assert isinstance(result, results.BindAddressResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class LogoutResponse(ResponseBase):
    _result: results.LogoutResult

    def __init__(self, result: results.LogoutResult) -> None:
        assert isinstance(result, results.LogoutResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class LoginResponse(ResponseBase):
    _result: results.LoginResult

    def __init__(self, result: results.LoginResult) -> None:
        assert isinstance(result, results.LoginResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class CreateAccountResponse(ResponseBase):
    _result: results.CreateAccountResult

    def __init__(self, result: results.CreateAccountResult) -> None:
        assert isinstance(result, results.CreateAccountResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class AddFriendResponse(ResponseBase):
    _result: results.AddFriendResult

    def __init__(self, result: results.AddFriendResult) -> None:
        assert isinstance(result, results.AddFriendResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class RemoveFriendResponse(ResponseBase):
    _result: results.RemoveFriendResult

    def __init__(self, result: results.RemoveFriendResult) -> None:
        assert isinstance(result, results.RemoveFriendResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class BlockUserResponse(ResponseBase):
    _result: results.BlockUserResult

    def __init__(self, result: results.BlockUserResult) -> None:
        assert isinstance(result, results.BlockUserResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class UnblockUserResponse(ResponseBase):
    _result: results.UnblockUserResult

    def __init__(self, result: results.UnblockUserResult) -> None:
        assert isinstance(result, results.UnblockUserResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class ListServersResponse(ResponseBase):
    _result: results.ListServersResult

    def __init__(self, result: results.ListServersResult) -> None:
        assert isinstance(result, results.ListServersResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class ListWorldsResponse(ResponseBase):
    _result: results.ListWorldsResult

    def __init__(self, result: results.ListWorldsResult) -> None:
        assert isinstance(result, results.ListWorldsResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class GetPeerAddressResponse(ResponseBase):
    _result: results.GetPeerAddressResult

    def __init__(self, result: results.GetPeerAddressResult) -> None:
        assert isinstance(result, results.GetPeerAddressResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class GetTicketResponse(ResponseBase):
    _result: results.GetTicketResult

    def __init__(self, result: results.GetTicketResult) -> None:
        assert isinstance(result, results.GetTicketResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class UnsupportedResponse(ResponseBase):
    _result: results.UnsupportedResult

    def __init__(self, result: results.UnsupportedResult) -> None:
        assert isinstance(result, results.UnsupportedResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class InvalidResponse(ResponseBase):
    _result: results.InvalidResult

    def __init__(self, result: results.InvalidResult) -> None:
        assert isinstance(result, results.InvalidResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result
