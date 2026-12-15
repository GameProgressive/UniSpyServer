from typing import Literal

from backends.library.abstractions.rpc import validate_packet
from core.contracts.gateway import Request


class TheaterRequest(Request):
    listener: Literal["Theater", "TheaterServer", "TheaterUDP", "TheaterServerUDP"] = (
        "Theater"
    )

    def check(self) -> None:
        validate_packet(self.listener, self)
