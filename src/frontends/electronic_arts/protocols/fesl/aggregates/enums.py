from enum import StrEnum


class Listener(StrEnum):
    FESL = "FESL"
    FESLSERVER = "FESLServer"


class CommandName(StrEnum):
    CONNECT = "Connect"
    DISCONNECT = "Disconnect"
    KEEPALIVE = "KeepAlive"
    GETENTITLEMENTS = "GetEntitlements"
    GETENTITLEMENTCOUNT = "GetEntitlementCount"
    HELLO = "Hello"
    GOODBYE = "Goodbye"
    GETPINGSITES = "GetPingSites"
    GETTELEMETRYTOKEN = "GetTelemetryToken"
    LOGIN = "Login"
    GAMESPYPREAUTH = "GameSpyPreAuth"
    GETPERSONAS = "GetPersonas"
    LOGINPERSONA = "LoginPersona"
    GETACCOUNT = "GetAccount"
    ENTITLEGAME = "EntitleGame"
    ENTITLEUSER = "EntitleUser"
