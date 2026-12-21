from core.contracts.sony_computer_entertainment.commands import Command


def identify_tcp(
    method: str, data: Command, actions: dict[int, str], tags: dict[int, str]
) -> str | None:
    if method in ("OPEN", "CLOSE", "TICK") and data.tag == -1 and not data.payload:
        return {"OPEN": "Connect", "CLOSE": "Disconnect", "TICK": "KeepAlive"}[method]
    if method != "TCP" or len(data.payload) > 8192:
        return None
    if data.tag == 11:
        return actions.get(data.code)
    return tags.get(data.tag)
