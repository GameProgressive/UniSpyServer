from typing import Literal

import core.contracts.ea.packets as packets
import core.contracts.gateway as gateway


class BlazeRedirectorRequest(gateway.Request):
    command: packets.Redirect
    listener: Literal["BlazeRedirector"] = "BlazeRedirector"
