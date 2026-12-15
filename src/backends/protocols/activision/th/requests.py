from typing import Literal

from backends.library.abstractions.rpc import validate_packet
from core.contracts.gateway import Request
from core.contracts.tonyhawk import Command


class TonyHawkRequest(Request):
    data: Command
    listener: Literal["TonyHawk"] = "TonyHawk"

    def check(self) -> None:
        validate_packet(self.listener, self)
