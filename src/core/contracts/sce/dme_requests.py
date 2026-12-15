from typing import Literal

import core.contracts.gateway as gateway
import core.contracts.sce.dme_commands as commands


class RequestBase(gateway.Request):
    command: commands.Command
    listener: Literal["DME", "DMEUDP", "DMENat"] = "DME"


class ConnectRequest(RequestBase):
    command: commands.ConnectRequest


class DisconnectRequest(RequestBase):
    command: commands.DisconnectRequest


class KeepAliveRequest(RequestBase):
    command: commands.KeepAliveRequest


class EchoRequest(RequestBase):
    command: commands.EchoRequest


class AdmitServerRequest(RequestBase):
    command: commands.AdmitServerRequest


class AdmitPlayerRequest(RequestBase):
    command: commands.AdmitPlayerRequest


class ReadyRequest(RequestBase):
    command: commands.ReadyRequest


class ReadyRequireRequest(RequestBase):
    command: commands.ReadyRequireRequest


class ReadyTcpRequest(RequestBase):
    command: commands.ReadyTcpRequest


class SetReceiveFlagRequest(RequestBase):
    command: commands.SetReceiveFlagRequest


class BroadcastRequest(RequestBase):
    command: commands.BroadcastRequest


class UnicastRequest(RequestBase):
    command: commands.UnicastRequest


class MulticastRequest(RequestBase):
    command: commands.MulticastRequest


class EndGameRequest(RequestBase):
    command: commands.EndGameRequest


class StartGameRequest(RequestBase):
    command: commands.StartGameRequest


class BeginGameSessionRequest(RequestBase):
    command: commands.BeginGameSessionRequest


class AddressProbeRequest(RequestBase):
    command: commands.AddressProbeRequest


class BindAddressRequest(RequestBase):
    command: commands.BindAddressRequest


class EchoDatagramRequest(RequestBase):
    command: commands.EchoDatagramRequest


class BroadcastDatagramRequest(RequestBase):
    command: commands.BroadcastDatagramRequest


class UnicastDatagramRequest(RequestBase):
    command: commands.UnicastDatagramRequest


class MulticastDatagramRequest(RequestBase):
    command: commands.MulticastDatagramRequest
