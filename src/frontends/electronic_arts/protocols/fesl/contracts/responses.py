from frontends.electronic_arts.library.frames import message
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
        result = self._result
        if result.close or result.status != 200 or result.frames:
            self.sending_buffer = result
            return
        self.sending_buffer = result.model_copy(
            update={
                "frames": [
                    message(
                        "fsys",
                        0x80000000,
                        {
                            "TXN": "MemCheck",
                            "memcheck.[]": 0,
                            "type": 0,
                            "salt": 0,
                            "result": "",
                        },
                    )
                ]
            }
        )


class GetEntitlementsResponse(ResponseBase):
    _result: results.GetEntitlementsResult

    def __init__(self, result: results.GetEntitlementsResult) -> None:
        assert isinstance(result, results.GetEntitlementsResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class GetEntitlementCountResponse(ResponseBase):
    _result: results.GetEntitlementCountResult

    def __init__(self, result: results.GetEntitlementCountResult) -> None:
        assert isinstance(result, results.GetEntitlementCountResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class HelloResponse(ResponseBase):
    _result: results.HelloResult

    def __init__(self, result: results.HelloResult) -> None:
        assert isinstance(result, results.HelloResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class GoodbyeResponse(ResponseBase):
    _result: results.GoodbyeResult

    def __init__(self, result: results.GoodbyeResult) -> None:
        assert isinstance(result, results.GoodbyeResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class GetPingSitesResponse(ResponseBase):
    _result: results.GetPingSitesResult

    def __init__(self, result: results.GetPingSitesResult) -> None:
        assert isinstance(result, results.GetPingSitesResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class GetTelemetryTokenResponse(ResponseBase):
    _result: results.GetTelemetryTokenResult

    def __init__(self, result: results.GetTelemetryTokenResult) -> None:
        assert isinstance(result, results.GetTelemetryTokenResult)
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


class GameSpyPreAuthResponse(ResponseBase):
    _result: results.GameSpyPreAuthResult

    def __init__(self, result: results.GameSpyPreAuthResult) -> None:
        assert isinstance(result, results.GameSpyPreAuthResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class GetPersonasResponse(ResponseBase):
    _result: results.GetPersonasResult

    def __init__(self, result: results.GetPersonasResult) -> None:
        assert isinstance(result, results.GetPersonasResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class LoginPersonaResponse(ResponseBase):
    _result: results.LoginPersonaResult

    def __init__(self, result: results.LoginPersonaResult) -> None:
        assert isinstance(result, results.LoginPersonaResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class GetAccountResponse(ResponseBase):
    _result: results.GetAccountResult

    def __init__(self, result: results.GetAccountResult) -> None:
        assert isinstance(result, results.GetAccountResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class EntitleGameResponse(ResponseBase):
    _result: results.EntitleGameResult

    def __init__(self, result: results.EntitleGameResult) -> None:
        assert isinstance(result, results.EntitleGameResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class EntitleUserResponse(ResponseBase):
    _result: results.EntitleUserResult

    def __init__(self, result: results.EntitleUserResult) -> None:
        assert isinstance(result, results.EntitleUserResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result
