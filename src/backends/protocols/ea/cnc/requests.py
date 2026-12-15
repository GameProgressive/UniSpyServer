from typing import Literal

from backends.library.abstractions.rpc import validate_packet
from core.contracts.ea.packets import Ladder
from core.contracts.gateway import Request


class CNCOnlineRequest(Request):
    data: Ladder
    listener: Literal["CNCOnline", "CNCLadder"] = "CNCOnline"

    def check(self) -> None:
        validate_packet(self.listener, self)
