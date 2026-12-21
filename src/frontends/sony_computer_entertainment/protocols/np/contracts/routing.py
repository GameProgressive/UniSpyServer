from core.contracts.sony_computer_entertainment.np_commands import Command

ACTIONS = {
    0: "Login",
    1: "Logout",
    2: "CreateAccount",
    4: "AddFriend",
    5: "RemoveFriend",
    6: "BlockUser",
    7: "UnblockUser",
    8: "ListServers",
    9: "ListWorlds",
    21: "GetPeerAddress",
    22: "GetTicket",
}


def identify(method: str, path: str, data: Command) -> str | None:
    if method == "TCP" and data.code is not None:
        return ACTIONS.get(
            data.code,
            "Unsupported" if 10 <= data.code <= 20 or data.code == 23 else "Invalid",
        )
    if data.code is not None:
        return None
    if method == "UDP":
        return "BindAddress"
    if data.values or data.service or data.cookie or data.uid is not None:
        return None
    return {"OPEN": "Connect", "CLOSE": "Disconnect", "TICK": "KeepAlive"}.get(method)
