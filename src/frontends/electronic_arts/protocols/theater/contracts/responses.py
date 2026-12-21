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
            update={"frames": [message("PING", 0, {"TID": 0})]}
        )


class CreateGameResponse(ResponseBase):
    _result: results.CreateGameResult

    def __init__(self, result: results.CreateGameResult) -> None:
        assert isinstance(result, results.CreateGameResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class GetGameDataResponse(ResponseBase):
    _result: results.GetGameDataResult

    def __init__(self, result: results.GetGameDataResult) -> None:
        assert isinstance(result, results.GetGameDataResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class UpdateGameResponse(ResponseBase):
    _result: results.UpdateGameResult

    def __init__(self, result: results.UpdateGameResult) -> None:
        assert isinstance(result, results.UpdateGameResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class EnterGameResponse(ResponseBase):
    _result: results.EnterGameResult

    def __init__(self, result: results.EnterGameResult) -> None:
        assert isinstance(result, results.EnterGameResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class UpdatePlayerResponse(ResponseBase):
    _result: results.UpdatePlayerResult

    def __init__(self, result: results.UpdatePlayerResult) -> None:
        assert isinstance(result, results.UpdatePlayerResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class PlayerEnterResponse(ResponseBase):
    _result: results.PlayerEnterResult

    def __init__(self, result: results.PlayerEnterResult) -> None:
        assert isinstance(result, results.PlayerEnterResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class PlayerLeaveResponse(ResponseBase):
    _result: results.PlayerLeaveResult

    def __init__(self, result: results.PlayerLeaveResult) -> None:
        assert isinstance(result, results.PlayerLeaveResult)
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


class PingResponse(ResponseBase):
    _result: results.PingResult

    def __init__(self, result: results.PingResult) -> None:
        assert isinstance(result, results.PingResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class HandshakeResponse(ResponseBase):
    _result: results.HandshakeResult

    def __init__(self, result: results.HandshakeResult) -> None:
        assert isinstance(result, results.HandshakeResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class UserResponse(ResponseBase):
    _result: results.UserResult

    def __init__(self, result: results.UserResult) -> None:
        assert isinstance(result, results.UserResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result
