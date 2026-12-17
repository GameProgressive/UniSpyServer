from enum import StrEnum


class Listener(StrEnum):
    MUIS = "MUIS"
    MUISAPI = "MUISApi"


class CommandName(StrEnum):
    CONNECT = "Connect"
    DISCONNECT = "Disconnect"
    KEEPALIVE = "KeepAlive"
    AUTHORIZE = "Authorize"
    ECHO = "Echo"
    GETUNIVERSEINFORMATION = "GetUniverseInformation"
    GETSTATS = "GetStats"
    UPDATESTATS = "UpdateStats"
    GETACCOUNT = "GetAccount"
    FINDACCOUNT = "FindAccount"
    GETLEADERBOARD = "GetLeaderboard"
    GETCLAN = "GetClan"
    GETCLANMEMBERS = "GetClanMembers"
    ANNOUNCEMENTS = "Announcements"
    UNIVERSESTATUS = "UniverseStatus"
    UNKNOWNRESOURCE = "UnknownResource"
