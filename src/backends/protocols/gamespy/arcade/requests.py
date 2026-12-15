from typing import Literal

from backends.library.abstractions.rpc import validate_packet
from core.contracts.gateway import Request


class ArcadeRequest(Request):
    listener: Literal["Arcade"] = "Arcade"

    def check(self) -> None:
        validate_packet(self.listener, self)
