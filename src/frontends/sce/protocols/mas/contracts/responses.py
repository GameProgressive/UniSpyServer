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


class AuthorizeResponse(ResponseBase):
    _result: results.AuthorizeResult

    def __init__(self, result: results.AuthorizeResult) -> None:
        assert isinstance(result, results.AuthorizeResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class EchoResponse(ResponseBase):
    _result: results.EchoResult

    def __init__(self, result: results.EchoResult) -> None:
        assert isinstance(result, results.EchoResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class BeginSessionResponse(ResponseBase):
    _result: results.BeginSessionResult

    def __init__(self, result: results.BeginSessionResult) -> None:
        assert isinstance(result, results.BeginSessionResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class ConfirmSessionResponse(ResponseBase):
    _result: results.ConfirmSessionResult

    def __init__(self, result: results.ConfirmSessionResult) -> None:
        assert isinstance(result, results.ConfirmSessionResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class ServerVersionResponse(ResponseBase):
    _result: results.ServerVersionResult

    def __init__(self, result: results.ServerVersionResult) -> None:
        assert isinstance(result, results.ServerVersionResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class GetMyAddressResponse(ResponseBase):
    _result: results.GetMyAddressResult

    def __init__(self, result: results.GetMyAddressResult) -> None:
        assert isinstance(result, results.GetMyAddressResult)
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


class LoginResponse(ResponseBase):
    _result: results.LoginResult

    def __init__(self, result: results.LoginResult) -> None:
        assert isinstance(result, results.LoginResult)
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


class EndSessionResponse(ResponseBase):
    _result: results.EndSessionResult

    def __init__(self, result: results.EndSessionResult) -> None:
        assert isinstance(result, results.EndSessionResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result
