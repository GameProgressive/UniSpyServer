from typing import Literal

import core.contracts.gateway as gateway

from . import packets as packets


class CNCManglerRequest(gateway.Request):
    command: packets.Observation
    listener: Literal["CNCMangler"] = "CNCMangler"
