from typing import Literal

from core.contracts.ea.packets import Redirect
from core.contracts.gateway import Request


class BlazeRedirectorRequest(Request):
    command: Redirect
    listener: Literal["BlazeRedirector"] = "BlazeRedirector"
