from enum import StrEnum


class Listener(StrEnum):
    MAS = "MAS"


class CommandName(StrEnum):
    CONNECT = "Connect"
    DISCONNECT = "Disconnect"
    KEEPALIVE = "KeepAlive"
    AUTHORIZE = "Authorize"
    ECHO = "Echo"
    BEGINSESSION = "BeginSession"
    CONFIRMSESSION = "ConfirmSession"
    SERVERVERSION = "ServerVersion"
    GETMYADDRESS = "GetMyAddress"
    CREATEACCOUNT = "CreateAccount"
    LOGIN = "Login"
    LOGOUT = "Logout"
    ENDSESSION = "EndSession"
