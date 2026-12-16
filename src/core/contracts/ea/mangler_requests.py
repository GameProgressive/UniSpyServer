from typing import Literal

import core.contracts.ea.packets as packets
import core.contracts.gateway as gateway


class CNCManglerRequest(gateway.Request):
    command: packets.Observation
    listener: Literal["CNCMangler"] = "CNCMangler"
