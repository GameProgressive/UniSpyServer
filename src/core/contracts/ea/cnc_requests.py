from typing import Literal

from core.contracts.ea.packets import Ladder
from core.contracts.gateway import Request


class CNCOnlineRequest(Request):
    command: Ladder
    listener: Literal["CNCOnline", "CNCLadder"] = "CNCOnline"
