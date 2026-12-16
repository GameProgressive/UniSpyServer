from enum import StrEnum


class Listener(StrEnum):
    THEATER = "Theater"
    THEATERSERVER = "TheaterServer"
    THEATERUDP = "TheaterUDP"
    THEATERSERVERUDP = "TheaterServerUDP"


class CommandName(StrEnum):
    CONNECT = "Connect"
    DISCONNECT = "Disconnect"
    KEEPALIVE = "KeepAlive"
    CREATEGAME = "CreateGame"
    GETGAMEDATA = "GetGameData"
    UPDATEGAME = "UpdateGame"
    ENTERGAME = "EnterGame"
    UPDATEPLAYER = "UpdatePlayer"
    PLAYERENTER = "PlayerEnter"
    PLAYERLEAVE = "PlayerLeave"
    ECHO = "Echo"
    PING = "Ping"
    HANDSHAKE = "Handshake"
    USER = "User"
