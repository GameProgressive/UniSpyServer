from typing import Literal

from core.contracts.ea.packets import Observation
from core.contracts.gateway import Request


class CNCManglerRequest(Request):
    command: Observation
    listener: Literal["CNCMangler"] = "CNCMangler"
