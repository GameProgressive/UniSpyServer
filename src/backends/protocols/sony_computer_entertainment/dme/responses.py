from backends.library.abstractions.contracts import DataResponse
from core.contracts.sony_computer_entertainment import dme_commands as api


class ConnectResponse(DataResponse):
    result: api.ConnectResult


class DisconnectResponse(DataResponse):
    result: api.DisconnectResult


class KeepAliveResponse(DataResponse):
    result: api.KeepAliveResult


class EchoResponse(DataResponse):
    result: api.EchoResult


class AdmitServerResponse(DataResponse):
    result: api.AdmitServerResult


class AdmitPlayerResponse(DataResponse):
    result: api.AdmitPlayerResult


class ReadyResponse(DataResponse):
    result: api.ReadyResult


class ReadyRequireResponse(DataResponse):
    result: api.ReadyRequireResult


class ReadyTcpResponse(DataResponse):
    result: api.ReadyTcpResult


class SetReceiveFlagResponse(DataResponse):
    result: api.SetReceiveFlagResult


class BroadcastResponse(DataResponse):
    result: api.BroadcastResult


class UnicastResponse(DataResponse):
    result: api.UnicastResult


class MulticastResponse(DataResponse):
    result: api.MulticastResult


class EndGameResponse(DataResponse):
    result: api.EndGameResult


class StartGameResponse(DataResponse):
    result: api.StartGameResult


class BeginGameSessionResponse(DataResponse):
    result: api.BeginGameSessionResult


class AddressProbeResponse(DataResponse):
    result: api.AddressProbeResult


class BindAddressResponse(DataResponse):
    result: api.BindAddressResult


class EchoDatagramResponse(DataResponse):
    result: api.EchoDatagramResult


class BroadcastDatagramResponse(DataResponse):
    result: api.BroadcastDatagramResult


class UnicastDatagramResponse(DataResponse):
    result: api.UnicastDatagramResult


class MulticastDatagramResponse(DataResponse):
    result: api.MulticastDatagramResult
