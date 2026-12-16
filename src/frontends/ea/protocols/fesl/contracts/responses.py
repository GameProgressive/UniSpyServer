from core.contracts.ea.commands import message
from ..abstractions.contracts import ResponseBase
from . import results


class ConnectResponse(ResponseBase):
    model = results.ConnectResult


class DisconnectResponse(ResponseBase):
    model = results.DisconnectResult


class KeepAliveResponse(ResponseBase):
    model = results.KeepAliveResult

    def build(self):
        result = self._result
        assert isinstance(result, results.KeepAliveResult)
        if result.close or result.status != 200 or result.frames:
            return result
        return result.model_copy(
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
    model = results.GetEntitlementsResult


class GetEntitlementCountResponse(ResponseBase):
    model = results.GetEntitlementCountResult


class HelloResponse(ResponseBase):
    model = results.HelloResult


class GoodbyeResponse(ResponseBase):
    model = results.GoodbyeResult


class GetPingSitesResponse(ResponseBase):
    model = results.GetPingSitesResult


class GetTelemetryTokenResponse(ResponseBase):
    model = results.GetTelemetryTokenResult


class LoginResponse(ResponseBase):
    model = results.LoginResult


class GameSpyPreAuthResponse(ResponseBase):
    model = results.GameSpyPreAuthResult


class GetPersonasResponse(ResponseBase):
    model = results.GetPersonasResult


class LoginPersonaResponse(ResponseBase):
    model = results.LoginPersonaResult


class GetAccountResponse(ResponseBase):
    model = results.GetAccountResult


class EntitleGameResponse(ResponseBase):
    model = results.EntitleGameResult


class EntitleUserResponse(ResponseBase):
    model = results.EntitleUserResult
