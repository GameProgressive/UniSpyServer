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


class EchoResponse(ResponseBase):
    _result: results.EchoResult

    def __init__(self, result: results.EchoResult) -> None:
        assert isinstance(result, results.EchoResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class AdmitServerResponse(ResponseBase):
    _result: results.AdmitServerResult

    def __init__(self, result: results.AdmitServerResult) -> None:
        assert isinstance(result, results.AdmitServerResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class AdmitPlayerResponse(ResponseBase):
    _result: results.AdmitPlayerResult

    def __init__(self, result: results.AdmitPlayerResult) -> None:
        assert isinstance(result, results.AdmitPlayerResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class ReadyResponse(ResponseBase):
    _result: results.ReadyResult

    def __init__(self, result: results.ReadyResult) -> None:
        assert isinstance(result, results.ReadyResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class ReadyRequireResponse(ResponseBase):
    _result: results.ReadyRequireResult

    def __init__(self, result: results.ReadyRequireResult) -> None:
        assert isinstance(result, results.ReadyRequireResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class ReadyTcpResponse(ResponseBase):
    _result: results.ReadyTcpResult

    def __init__(self, result: results.ReadyTcpResult) -> None:
        assert isinstance(result, results.ReadyTcpResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class SetReceiveFlagResponse(ResponseBase):
    _result: results.SetReceiveFlagResult

    def __init__(self, result: results.SetReceiveFlagResult) -> None:
        assert isinstance(result, results.SetReceiveFlagResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class BroadcastResponse(ResponseBase):
    _result: results.BroadcastResult

    def __init__(self, result: results.BroadcastResult) -> None:
        assert isinstance(result, results.BroadcastResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class UnicastResponse(ResponseBase):
    _result: results.UnicastResult

    def __init__(self, result: results.UnicastResult) -> None:
        assert isinstance(result, results.UnicastResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class MulticastResponse(ResponseBase):
    _result: results.MulticastResult

    def __init__(self, result: results.MulticastResult) -> None:
        assert isinstance(result, results.MulticastResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class EndGameResponse(ResponseBase):
    _result: results.EndGameResult

    def __init__(self, result: results.EndGameResult) -> None:
        assert isinstance(result, results.EndGameResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class StartGameResponse(ResponseBase):
    _result: results.StartGameResult

    def __init__(self, result: results.StartGameResult) -> None:
        assert isinstance(result, results.StartGameResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class BeginGameSessionResponse(ResponseBase):
    _result: results.BeginGameSessionResult

    def __init__(self, result: results.BeginGameSessionResult) -> None:
        assert isinstance(result, results.BeginGameSessionResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class AddressProbeResponse(ResponseBase):
    _result: results.AddressProbeResult

    def __init__(self, result: results.AddressProbeResult) -> None:
        assert isinstance(result, results.AddressProbeResult)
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


class EchoDatagramResponse(ResponseBase):
    _result: results.EchoDatagramResult

    def __init__(self, result: results.EchoDatagramResult) -> None:
        assert isinstance(result, results.EchoDatagramResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class BroadcastDatagramResponse(ResponseBase):
    _result: results.BroadcastDatagramResult

    def __init__(self, result: results.BroadcastDatagramResult) -> None:
        assert isinstance(result, results.BroadcastDatagramResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class UnicastDatagramResponse(ResponseBase):
    _result: results.UnicastDatagramResult

    def __init__(self, result: results.UnicastDatagramResult) -> None:
        assert isinstance(result, results.UnicastDatagramResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result


class MulticastDatagramResponse(ResponseBase):
    _result: results.MulticastDatagramResult

    def __init__(self, result: results.MulticastDatagramResult) -> None:
        assert isinstance(result, results.MulticastDatagramResult)
        super().__init__(result)

    def build(self) -> None:
        self.sending_buffer = self._result
