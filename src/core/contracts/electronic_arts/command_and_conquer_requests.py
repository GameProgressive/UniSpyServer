from typing import Literal

import core.contracts.gateway as gateway

from . import packets as packets


class CNCOnlineRequest(gateway.FlatRequest, packets.Ladder):
    listener: Literal["CNCOnline", "CNCLadder"] = "CNCOnline"
