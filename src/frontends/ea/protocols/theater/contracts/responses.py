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
        return result.model_copy(update={"frames": [message("PING", 0, {"TID": 0})]})


class CreateGameResponse(ResponseBase):
    model = results.CreateGameResult


class GetGameDataResponse(ResponseBase):
    model = results.GetGameDataResult


class UpdateGameResponse(ResponseBase):
    model = results.UpdateGameResult


class EnterGameResponse(ResponseBase):
    model = results.EnterGameResult


class UpdatePlayerResponse(ResponseBase):
    model = results.UpdatePlayerResult


class PlayerEnterResponse(ResponseBase):
    model = results.PlayerEnterResult


class PlayerLeaveResponse(ResponseBase):
    model = results.PlayerLeaveResult


class EchoResponse(ResponseBase):
    model = results.EchoResult


class PingResponse(ResponseBase):
    model = results.PingResult


class HandshakeResponse(ResponseBase):
    model = results.HandshakeResult


class UserResponse(ResponseBase):
    model = results.UserResult
