from fastapi import HTTPException

import backends.library.abstractions.contracts as lib
import core.contracts.sony_computer_entertainment.dme_commands as commands
import core.contracts.sony_computer_entertainment.dme_requests as fnt
from backends.library.abstractions.rest import validate_packet


class RequestBase(lib.RequestBase):
    data: fnt.RequestBase

    def check(self) -> None:
        packet = self.data
        validate_packet(packet.listener, packet)
        if packet.body or packet.command.operation != commands.identify(
            packet.method, packet.path, packet.command
        ):
            raise HTTPException(400, "Command does not match request")


class ConnectRequest(RequestBase):
    data: fnt.ConnectRequest


class DisconnectRequest(RequestBase):
    data: fnt.DisconnectRequest


class KeepAliveRequest(RequestBase):
    data: fnt.KeepAliveRequest


class EchoRequest(RequestBase):
    data: fnt.EchoRequest


class AdmitServerRequest(RequestBase):
    data: fnt.AdmitServerRequest


class AdmitPlayerRequest(RequestBase):
    data: fnt.AdmitPlayerRequest


class ReadyRequest(RequestBase):
    data: fnt.ReadyRequest


class ReadyRequireRequest(RequestBase):
    data: fnt.ReadyRequireRequest


class ReadyTcpRequest(RequestBase):
    data: fnt.ReadyTcpRequest


class SetReceiveFlagRequest(RequestBase):
    data: fnt.SetReceiveFlagRequest


class BroadcastRequest(RequestBase):
    data: fnt.BroadcastRequest


class UnicastRequest(RequestBase):
    data: fnt.UnicastRequest


class MulticastRequest(RequestBase):
    data: fnt.MulticastRequest


class EndGameRequest(RequestBase):
    data: fnt.EndGameRequest


class StartGameRequest(RequestBase):
    data: fnt.StartGameRequest


class BeginGameSessionRequest(RequestBase):
    data: fnt.BeginGameSessionRequest


class AddressProbeRequest(RequestBase):
    data: fnt.AddressProbeRequest


class BindAddressRequest(RequestBase):
    data: fnt.BindAddressRequest


class EchoDatagramRequest(RequestBase):
    data: fnt.EchoDatagramRequest


class BroadcastDatagramRequest(RequestBase):
    data: fnt.BroadcastDatagramRequest


class UnicastDatagramRequest(RequestBase):
    data: fnt.UnicastDatagramRequest


class MulticastDatagramRequest(RequestBase):
    data: fnt.MulticastDatagramRequest
