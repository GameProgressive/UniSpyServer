from core.contracts.sony_computer_entertainment.dme_commands import Command
from frontends.sony_computer_entertainment.library.medius.routing import identify_tcp

UDP = {
    5: "EchoDatagram",
    22: "BindAddress",
    2: "BroadcastDatagram",
    3: "UnicastDatagram",
    4: "MulticastDatagram",
}

ACTIONS = {1283: "EndGame", 771: "StartGame", 259: "BeginGameSession"}
TAGS = {
    5: "Echo",
    0: "AdmitServer",
    21: "AdmitPlayer",
    23: "Ready",
    35: "ReadyRequire",
    33: "ReadyTcp",
    13: "SetReceiveFlag",
    2: "Broadcast",
    3: "Unicast",
    4: "Multicast",
}


def identify(method: str, path: str, data: Command) -> str | None:

    if method == "UDP":
        if path == "/nat":
            return (
                "AddressProbe"
                if data.tag == -1 and len(data.payload) == 4 and data.payload[-1] != 212
                else None
            )
        return UDP.get(data.tag) if len(data.payload) <= 8192 else None
    return identify_tcp(method, data, ACTIONS, TAGS)
