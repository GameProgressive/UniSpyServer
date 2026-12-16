import core.contracts.sce.dme_commands as fnt

from ..abstractions.contracts import RequestBase


class ConnectRequest(RequestBase):
    model = fnt.ConnectRequest


class DisconnectRequest(RequestBase):
    model = fnt.DisconnectRequest


class KeepAliveRequest(RequestBase):
    model = fnt.KeepAliveRequest


class EchoRequest(RequestBase):
    model = fnt.EchoRequest


class AdmitServerRequest(RequestBase):
    model = fnt.AdmitServerRequest


class AdmitPlayerRequest(RequestBase):
    model = fnt.AdmitPlayerRequest


class ReadyRequest(RequestBase):
    model = fnt.ReadyRequest


class ReadyRequireRequest(RequestBase):
    model = fnt.ReadyRequireRequest


class ReadyTcpRequest(RequestBase):
    model = fnt.ReadyTcpRequest


class SetReceiveFlagRequest(RequestBase):
    model = fnt.SetReceiveFlagRequest


class BroadcastRequest(RequestBase):
    model = fnt.BroadcastRequest


class UnicastRequest(RequestBase):
    model = fnt.UnicastRequest


class MulticastRequest(RequestBase):
    model = fnt.MulticastRequest


class EndGameRequest(RequestBase):
    model = fnt.EndGameRequest


class StartGameRequest(RequestBase):
    model = fnt.StartGameRequest


class BeginGameSessionRequest(RequestBase):
    model = fnt.BeginGameSessionRequest


class AddressProbeRequest(RequestBase):
    model = fnt.AddressProbeRequest


class BindAddressRequest(RequestBase):
    model = fnt.BindAddressRequest


class EchoDatagramRequest(RequestBase):
    model = fnt.EchoDatagramRequest


class BroadcastDatagramRequest(RequestBase):
    model = fnt.BroadcastDatagramRequest


class UnicastDatagramRequest(RequestBase):
    model = fnt.UnicastDatagramRequest


class MulticastDatagramRequest(RequestBase):
    model = fnt.MulticastDatagramRequest
