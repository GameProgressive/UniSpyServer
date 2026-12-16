from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class ConnectHandler(CmdHandlerBase):
    _request: requests.ConnectRequest
    _response: responses.ConnectResponse
    _result: results.ConnectResult


class DisconnectHandler(CmdHandlerBase):
    _request: requests.DisconnectRequest
    _response: responses.DisconnectResponse
    _result: results.DisconnectResult


class KeepAliveHandler(CmdHandlerBase):
    _request: requests.KeepAliveRequest
    _response: responses.KeepAliveResponse
    _result: results.KeepAliveResult


class EchoHandler(CmdHandlerBase):
    _request: requests.EchoRequest
    _response: responses.EchoResponse
    _result: results.EchoResult


class AdmitServerHandler(CmdHandlerBase):
    _request: requests.AdmitServerRequest
    _response: responses.AdmitServerResponse
    _result: results.AdmitServerResult


class AdmitPlayerHandler(CmdHandlerBase):
    _request: requests.AdmitPlayerRequest
    _response: responses.AdmitPlayerResponse
    _result: results.AdmitPlayerResult


class ReadyHandler(CmdHandlerBase):
    _request: requests.ReadyRequest
    _response: responses.ReadyResponse
    _result: results.ReadyResult


class ReadyRequireHandler(CmdHandlerBase):
    _request: requests.ReadyRequireRequest
    _response: responses.ReadyRequireResponse
    _result: results.ReadyRequireResult


class ReadyTcpHandler(CmdHandlerBase):
    _request: requests.ReadyTcpRequest
    _response: responses.ReadyTcpResponse
    _result: results.ReadyTcpResult


class SetReceiveFlagHandler(CmdHandlerBase):
    _request: requests.SetReceiveFlagRequest
    _response: responses.SetReceiveFlagResponse
    _result: results.SetReceiveFlagResult


class BroadcastHandler(CmdHandlerBase):
    _request: requests.BroadcastRequest
    _response: responses.BroadcastResponse
    _result: results.BroadcastResult


class UnicastHandler(CmdHandlerBase):
    _request: requests.UnicastRequest
    _response: responses.UnicastResponse
    _result: results.UnicastResult


class MulticastHandler(CmdHandlerBase):
    _request: requests.MulticastRequest
    _response: responses.MulticastResponse
    _result: results.MulticastResult


class EndGameHandler(CmdHandlerBase):
    _request: requests.EndGameRequest
    _response: responses.EndGameResponse
    _result: results.EndGameResult


class StartGameHandler(CmdHandlerBase):
    _request: requests.StartGameRequest
    _response: responses.StartGameResponse
    _result: results.StartGameResult


class BeginGameSessionHandler(CmdHandlerBase):
    _request: requests.BeginGameSessionRequest
    _response: responses.BeginGameSessionResponse
    _result: results.BeginGameSessionResult


class AddressProbeHandler(CmdHandlerBase):
    _request: requests.AddressProbeRequest
    _response: responses.AddressProbeResponse
    _result: results.AddressProbeResult


class BindAddressHandler(CmdHandlerBase):
    _request: requests.BindAddressRequest
    _response: responses.BindAddressResponse
    _result: results.BindAddressResult


class EchoDatagramHandler(CmdHandlerBase):
    _request: requests.EchoDatagramRequest
    _response: responses.EchoDatagramResponse
    _result: results.EchoDatagramResult


class BroadcastDatagramHandler(CmdHandlerBase):
    _request: requests.BroadcastDatagramRequest
    _response: responses.BroadcastDatagramResponse
    _result: results.BroadcastDatagramResult


class UnicastDatagramHandler(CmdHandlerBase):
    _request: requests.UnicastDatagramRequest
    _response: responses.UnicastDatagramResponse
    _result: results.UnicastDatagramResult


class MulticastDatagramHandler(CmdHandlerBase):
    _request: requests.MulticastDatagramRequest
    _response: responses.MulticastDatagramResponse
    _result: results.MulticastDatagramResult
