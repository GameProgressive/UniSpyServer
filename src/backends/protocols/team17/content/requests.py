from typing import Literal

from backends.library.abstractions.rpc import validate_packet
from core.contracts.gateway import Request


class Team17Request(Request):
    listener: Literal["Team17"] = "Team17"

    def check(self) -> None:
        validate_packet(self.listener, self)
