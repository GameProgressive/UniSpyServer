from typing import Literal

from .commands import Command, Reply


class ConnectRequest(Command):
    operation: Literal["Connect"]


class ConnectResult(Reply):
    operation: Literal["Connect"] = "Connect"


class DisconnectRequest(Command):
    operation: Literal["Disconnect"]


class DisconnectResult(Reply):
    operation: Literal["Disconnect"] = "Disconnect"


class KeepAliveRequest(Command):
    operation: Literal["KeepAlive"]


class KeepAliveResult(Reply):
    operation: Literal["KeepAlive"] = "KeepAlive"


class EchoRequest(Command):
    operation: Literal["Echo"]


class EchoResult(Reply):
    operation: Literal["Echo"] = "Echo"


class AdmitServerRequest(Command):
    operation: Literal["AdmitServer"]


class AdmitServerResult(Reply):
    operation: Literal["AdmitServer"] = "AdmitServer"


class AdmitPlayerRequest(Command):
    operation: Literal["AdmitPlayer"]


class AdmitPlayerResult(Reply):
    operation: Literal["AdmitPlayer"] = "AdmitPlayer"


class ReadyRequest(Command):
    operation: Literal["Ready"]


class ReadyResult(Reply):
    operation: Literal["Ready"] = "Ready"


class ReadyRequireRequest(Command):
    operation: Literal["ReadyRequire"]


class ReadyRequireResult(Reply):
    operation: Literal["ReadyRequire"] = "ReadyRequire"


class ReadyTcpRequest(Command):
    operation: Literal["ReadyTcp"]


class ReadyTcpResult(Reply):
    operation: Literal["ReadyTcp"] = "ReadyTcp"


class SetReceiveFlagRequest(Command):
    operation: Literal["SetReceiveFlag"]


class SetReceiveFlagResult(Reply):
    operation: Literal["SetReceiveFlag"] = "SetReceiveFlag"


class BroadcastRequest(Command):
    operation: Literal["Broadcast"]


class BroadcastResult(Reply):
    operation: Literal["Broadcast"] = "Broadcast"


class UnicastRequest(Command):
    operation: Literal["Unicast"]


class UnicastResult(Reply):
    operation: Literal["Unicast"] = "Unicast"


class MulticastRequest(Command):
    operation: Literal["Multicast"]


class MulticastResult(Reply):
    operation: Literal["Multicast"] = "Multicast"


class EndGameRequest(Command):
    operation: Literal["EndGame"]


class EndGameResult(Reply):
    operation: Literal["EndGame"] = "EndGame"


class StartGameRequest(Command):
    operation: Literal["StartGame"]


class StartGameResult(Reply):
    operation: Literal["StartGame"] = "StartGame"


class BeginGameSessionRequest(Command):
    operation: Literal["BeginGameSession"]


class BeginGameSessionResult(Reply):
    operation: Literal["BeginGameSession"] = "BeginGameSession"


class AddressProbeRequest(Command):
    operation: Literal["AddressProbe"]


class AddressProbeResult(Reply):
    operation: Literal["AddressProbe"] = "AddressProbe"


class BindAddressRequest(Command):
    operation: Literal["BindAddress"]


class BindAddressResult(Reply):
    operation: Literal["BindAddress"] = "BindAddress"


class EchoDatagramRequest(Command):
    operation: Literal["EchoDatagram"]


class EchoDatagramResult(Reply):
    operation: Literal["EchoDatagram"] = "EchoDatagram"


class BroadcastDatagramRequest(Command):
    operation: Literal["BroadcastDatagram"]


class BroadcastDatagramResult(Reply):
    operation: Literal["BroadcastDatagram"] = "BroadcastDatagram"


class UnicastDatagramRequest(Command):
    operation: Literal["UnicastDatagram"]


class UnicastDatagramResult(Reply):
    operation: Literal["UnicastDatagram"] = "UnicastDatagram"


class MulticastDatagramRequest(Command):
    operation: Literal["MulticastDatagram"]


class MulticastDatagramResult(Reply):
    operation: Literal["MulticastDatagram"] = "MulticastDatagram"


REQUESTS = {
    "Connect": ConnectRequest,
    "Disconnect": DisconnectRequest,
    "KeepAlive": KeepAliveRequest,
    "Echo": EchoRequest,
    "AdmitServer": AdmitServerRequest,
    "AdmitPlayer": AdmitPlayerRequest,
    "Ready": ReadyRequest,
    "ReadyRequire": ReadyRequireRequest,
    "ReadyTcp": ReadyTcpRequest,
    "SetReceiveFlag": SetReceiveFlagRequest,
    "Broadcast": BroadcastRequest,
    "Unicast": UnicastRequest,
    "Multicast": MulticastRequest,
    "EndGame": EndGameRequest,
    "StartGame": StartGameRequest,
    "BeginGameSession": BeginGameSessionRequest,
    "AddressProbe": AddressProbeRequest,
    "BindAddress": BindAddressRequest,
    "EchoDatagram": EchoDatagramRequest,
    "BroadcastDatagram": BroadcastDatagramRequest,
    "UnicastDatagram": UnicastDatagramRequest,
    "MulticastDatagram": MulticastDatagramRequest,
}
