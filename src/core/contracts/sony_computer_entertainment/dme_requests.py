from typing import Literal

import core.contracts.gateway as gateway

from . import dme_commands as commands


class RequestBase(gateway.FlatRequest, commands.Command):
    listener: Literal["DME", "DMEUDP", "DMENat"] = "DME"


class ConnectRequest(commands.ConnectRequest, RequestBase):
    pass


class DisconnectRequest(commands.DisconnectRequest, RequestBase):
    pass


class KeepAliveRequest(commands.KeepAliveRequest, RequestBase):
    pass


class EchoRequest(commands.EchoRequest, RequestBase):
    pass


class AdmitServerRequest(commands.AdmitServerRequest, RequestBase):
    pass


class AdmitPlayerRequest(commands.AdmitPlayerRequest, RequestBase):
    pass


class ReadyRequest(commands.ReadyRequest, RequestBase):
    pass


class ReadyRequireRequest(commands.ReadyRequireRequest, RequestBase):
    pass


class ReadyTcpRequest(commands.ReadyTcpRequest, RequestBase):
    pass


class SetReceiveFlagRequest(commands.SetReceiveFlagRequest, RequestBase):
    pass


class BroadcastRequest(commands.BroadcastRequest, RequestBase):
    pass


class UnicastRequest(commands.UnicastRequest, RequestBase):
    pass


class MulticastRequest(commands.MulticastRequest, RequestBase):
    pass


class EndGameRequest(commands.EndGameRequest, RequestBase):
    pass


class StartGameRequest(commands.StartGameRequest, RequestBase):
    pass


class BeginGameSessionRequest(commands.BeginGameSessionRequest, RequestBase):
    pass


class AddressProbeRequest(commands.AddressProbeRequest, RequestBase):
    pass


class BindAddressRequest(commands.BindAddressRequest, RequestBase):
    pass


class EchoDatagramRequest(commands.EchoDatagramRequest, RequestBase):
    pass


class BroadcastDatagramRequest(commands.BroadcastDatagramRequest, RequestBase):
    pass


class UnicastDatagramRequest(commands.UnicastDatagramRequest, RequestBase):
    pass


class MulticastDatagramRequest(commands.MulticastDatagramRequest, RequestBase):
    pass
