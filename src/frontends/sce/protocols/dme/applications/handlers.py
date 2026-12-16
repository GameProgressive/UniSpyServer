from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class ConnectHandler(CmdHandlerBase):
    request_type = requests.ConnectRequest
    response_type = responses.ConnectResponse
    _result: results.ConnectResult


class DisconnectHandler(CmdHandlerBase):
    request_type = requests.DisconnectRequest
    response_type = responses.DisconnectResponse
    _result: results.DisconnectResult


class KeepAliveHandler(CmdHandlerBase):
    request_type = requests.KeepAliveRequest
    response_type = responses.KeepAliveResponse
    _result: results.KeepAliveResult


class EchoHandler(CmdHandlerBase):
    request_type = requests.EchoRequest
    response_type = responses.EchoResponse
    _result: results.EchoResult


class AdmitServerHandler(CmdHandlerBase):
    request_type = requests.AdmitServerRequest
    response_type = responses.AdmitServerResponse
    _result: results.AdmitServerResult


class AdmitPlayerHandler(CmdHandlerBase):
    request_type = requests.AdmitPlayerRequest
    response_type = responses.AdmitPlayerResponse
    _result: results.AdmitPlayerResult


class ReadyHandler(CmdHandlerBase):
    request_type = requests.ReadyRequest
    response_type = responses.ReadyResponse
    _result: results.ReadyResult


class ReadyRequireHandler(CmdHandlerBase):
    request_type = requests.ReadyRequireRequest
    response_type = responses.ReadyRequireResponse
    _result: results.ReadyRequireResult


class ReadyTcpHandler(CmdHandlerBase):
    request_type = requests.ReadyTcpRequest
    response_type = responses.ReadyTcpResponse
    _result: results.ReadyTcpResult


class SetReceiveFlagHandler(CmdHandlerBase):
    request_type = requests.SetReceiveFlagRequest
    response_type = responses.SetReceiveFlagResponse
    _result: results.SetReceiveFlagResult


class BroadcastHandler(CmdHandlerBase):
    request_type = requests.BroadcastRequest
    response_type = responses.BroadcastResponse
    _result: results.BroadcastResult


class UnicastHandler(CmdHandlerBase):
    request_type = requests.UnicastRequest
    response_type = responses.UnicastResponse
    _result: results.UnicastResult


class MulticastHandler(CmdHandlerBase):
    request_type = requests.MulticastRequest
    response_type = responses.MulticastResponse
    _result: results.MulticastResult


class EndGameHandler(CmdHandlerBase):
    request_type = requests.EndGameRequest
    response_type = responses.EndGameResponse
    _result: results.EndGameResult


class StartGameHandler(CmdHandlerBase):
    request_type = requests.StartGameRequest
    response_type = responses.StartGameResponse
    _result: results.StartGameResult


class BeginGameSessionHandler(CmdHandlerBase):
    request_type = requests.BeginGameSessionRequest
    response_type = responses.BeginGameSessionResponse
    _result: results.BeginGameSessionResult


class AddressProbeHandler(CmdHandlerBase):
    request_type = requests.AddressProbeRequest
    response_type = responses.AddressProbeResponse
    _result: results.AddressProbeResult


class BindAddressHandler(CmdHandlerBase):
    request_type = requests.BindAddressRequest
    response_type = responses.BindAddressResponse
    _result: results.BindAddressResult


class EchoDatagramHandler(CmdHandlerBase):
    request_type = requests.EchoDatagramRequest
    response_type = responses.EchoDatagramResponse
    _result: results.EchoDatagramResult


class BroadcastDatagramHandler(CmdHandlerBase):
    request_type = requests.BroadcastDatagramRequest
    response_type = responses.BroadcastDatagramResponse
    _result: results.BroadcastDatagramResult


class UnicastDatagramHandler(CmdHandlerBase):
    request_type = requests.UnicastDatagramRequest
    response_type = responses.UnicastDatagramResponse
    _result: results.UnicastDatagramResult


class MulticastDatagramHandler(CmdHandlerBase):
    request_type = requests.MulticastDatagramRequest
    response_type = responses.MulticastDatagramResponse
    _result: results.MulticastDatagramResult
