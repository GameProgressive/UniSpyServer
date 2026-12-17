from enum import StrEnum


class Listener(StrEnum):
    NP = "NP"
    NPUDP = "NPUDP"


class CommandName(StrEnum):
    CONNECT = "Connect"
    DISCONNECT = "Disconnect"
    KEEPALIVE = "KeepAlive"
    BINDADDRESS = "BindAddress"
    LOGOUT = "Logout"
    LOGIN = "Login"
    CREATEACCOUNT = "CreateAccount"
    ADDFRIEND = "AddFriend"
    REMOVEFRIEND = "RemoveFriend"
    BLOCKUSER = "BlockUser"
    UNBLOCKUSER = "UnblockUser"
    LISTSERVERS = "ListServers"
    LISTWORLDS = "ListWorlds"
    GETPEERADDRESS = "GetPeerAddress"
    GETTICKET = "GetTicket"
    UNSUPPORTED = "Unsupported"
    INVALID = "Invalid"
