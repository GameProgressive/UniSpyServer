from typing import Literal

import core.contracts.ea.packets as packets
import core.contracts.gateway as gateway


class CNCOnlineRequest(gateway.Request):
    command: packets.Ladder
    listener: Literal["CNCOnline", "CNCLadder"] = "CNCOnline"
