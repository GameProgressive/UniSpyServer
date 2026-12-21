from core.contracts.electronic_arts.theater_commands import Command

ACTIONS = {
    "CGAM": "CreateGame",
    "GDAT": "GetGameData",
    "UGAM": "UpdateGame",
    "EGAM": "EnterGame",
    "UPLA": "UpdatePlayer",
    "PENT": "PlayerEnter",
    "PLVT": "PlayerLeave",
    "ECHO": "Echo",
    "PING": "Ping",
    "CONN": "Handshake",
    "USER": "User",
}


def identify(method: str, path: str, data: Command) -> str | None:
    f = data.frame
    if f is None:
        return {"OPEN": "Connect", "TICK": "KeepAlive", "CLOSE": "Disconnect"}.get(
            method
        )

    if method == "UDP" and f.kind not in {"ECHO", "PING"}:
        return None
    if method == "TCP" and f.kind == "ECHO":
        return None
    return ACTIONS.get(f.kind) if method in {"TCP", "UDP"} else None
