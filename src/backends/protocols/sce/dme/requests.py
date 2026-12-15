from typing import Literal

from fastapi import HTTPException

from backends.library.abstractions.rpc import validate_packet
from core.contracts.gateway import Request
from core.contracts.sce import dme_commands as api


class Packet(Request):
    data: api.Command
    listener: Literal["DME", "DMEUDP", "DMENat"] = "DME"

    def check(self) -> None:
        validate_packet(self.listener, self)
        if self.body or self.data.operation != api.identify(
            self.method, self.path, self.data
        ):
            raise HTTPException(400, "Command does not match request")


class ConnectRequest(Packet):
    data: api.ConnectRequest


class DisconnectRequest(Packet):
    data: api.DisconnectRequest


class KeepAliveRequest(Packet):
    data: api.KeepAliveRequest


class EchoRequest(Packet):
    data: api.EchoRequest


class AdmitServerRequest(Packet):
    data: api.AdmitServerRequest


class AdmitPlayerRequest(Packet):
    data: api.AdmitPlayerRequest


class ReadyRequest(Packet):
    data: api.ReadyRequest


class ReadyRequireRequest(Packet):
    data: api.ReadyRequireRequest


class ReadyTcpRequest(Packet):
    data: api.ReadyTcpRequest


class SetReceiveFlagRequest(Packet):
    data: api.SetReceiveFlagRequest


class BroadcastRequest(Packet):
    data: api.BroadcastRequest


class UnicastRequest(Packet):
    data: api.UnicastRequest


class MulticastRequest(Packet):
    data: api.MulticastRequest


class EndGameRequest(Packet):
    data: api.EndGameRequest


class StartGameRequest(Packet):
    data: api.StartGameRequest


class BeginGameSessionRequest(Packet):
    data: api.BeginGameSessionRequest


class AddressProbeRequest(Packet):
    data: api.AddressProbeRequest


class BindAddressRequest(Packet):
    data: api.BindAddressRequest


class EchoDatagramRequest(Packet):
    data: api.EchoDatagramRequest


class BroadcastDatagramRequest(Packet):
    data: api.BroadcastDatagramRequest


class UnicastDatagramRequest(Packet):
    data: api.UnicastDatagramRequest


class MulticastDatagramRequest(Packet):
    data: api.MulticastDatagramRequest
