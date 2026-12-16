from ..abstractions.contracts import ResponseBase
from . import results


class ConnectResponse(ResponseBase):
    model = results.ConnectResult


class DisconnectResponse(ResponseBase):
    model = results.DisconnectResult


class KeepAliveResponse(ResponseBase):
    model = results.KeepAliveResult


class EchoResponse(ResponseBase):
    model = results.EchoResult


class AdmitServerResponse(ResponseBase):
    model = results.AdmitServerResult


class AdmitPlayerResponse(ResponseBase):
    model = results.AdmitPlayerResult


class ReadyResponse(ResponseBase):
    model = results.ReadyResult


class ReadyRequireResponse(ResponseBase):
    model = results.ReadyRequireResult


class ReadyTcpResponse(ResponseBase):
    model = results.ReadyTcpResult


class SetReceiveFlagResponse(ResponseBase):
    model = results.SetReceiveFlagResult


class BroadcastResponse(ResponseBase):
    model = results.BroadcastResult


class UnicastResponse(ResponseBase):
    model = results.UnicastResult


class MulticastResponse(ResponseBase):
    model = results.MulticastResult


class EndGameResponse(ResponseBase):
    model = results.EndGameResult


class StartGameResponse(ResponseBase):
    model = results.StartGameResult


class BeginGameSessionResponse(ResponseBase):
    model = results.BeginGameSessionResult


class AddressProbeResponse(ResponseBase):
    model = results.AddressProbeResult


class BindAddressResponse(ResponseBase):
    model = results.BindAddressResult


class EchoDatagramResponse(ResponseBase):
    model = results.EchoDatagramResult


class BroadcastDatagramResponse(ResponseBase):
    model = results.BroadcastDatagramResult


class UnicastDatagramResponse(ResponseBase):
    model = results.UnicastDatagramResult


class MulticastDatagramResponse(ResponseBase):
    model = results.MulticastDatagramResult
