from typing import Literal

from backends.library.abstractions.rpc import validate_packet
from core.contracts.ea.packets import Redirect
from core.contracts.gateway import Request


class BlazeRedirectorRequest(Request):
    data: Redirect
    listener: Literal["BlazeRedirector"] = "BlazeRedirector"

    def check(self) -> None:
        validate_packet(self.listener, self)
