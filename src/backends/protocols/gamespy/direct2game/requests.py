from typing import Literal

from backends.library.abstractions.rpc import validate_packet
from core.contracts.gateway import Request


class Direct2GameRequest(Request):
    listener: Literal["Direct2Game"] = "Direct2Game"

    def check(self) -> None:
        validate_packet(self.listener, self)
