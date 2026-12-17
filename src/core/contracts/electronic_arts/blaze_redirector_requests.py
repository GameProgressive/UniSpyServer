from typing import Literal

import core.contracts.gateway as gateway

from . import packets as packets


class BlazeRedirectorRequest(gateway.Request):
    command: packets.Redirect
    listener: Literal["BlazeRedirector"] = "BlazeRedirector"
