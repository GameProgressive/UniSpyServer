from enum import StrEnum


class Listener(StrEnum):
    DME = "DME"
    DMEUDP = "DMEUDP"
    DMENAT = "DMENat"


class CommandName(StrEnum):
    CONNECT = "Connect"
    DISCONNECT = "Disconnect"
    KEEPALIVE = "KeepAlive"
    ECHO = "Echo"
    ADMITSERVER = "AdmitServer"
    ADMITPLAYER = "AdmitPlayer"
    READY = "Ready"
    READYREQUIRE = "ReadyRequire"
    READYTCP = "ReadyTcp"
    SETRECEIVEFLAG = "SetReceiveFlag"
    BROADCAST = "Broadcast"
    UNICAST = "Unicast"
    MULTICAST = "Multicast"
    ENDGAME = "EndGame"
    STARTGAME = "StartGame"
    BEGINGAMESESSION = "BeginGameSession"
    ADDRESSPROBE = "AddressProbe"
    BINDADDRESS = "BindAddress"
    ECHODATAGRAM = "EchoDatagram"
    BROADCASTDATAGRAM = "BroadcastDatagram"
    UNICASTDATAGRAM = "UnicastDatagram"
    MULTICASTDATAGRAM = "MulticastDatagram"
