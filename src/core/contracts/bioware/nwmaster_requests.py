from typing import Literal

from core.contracts.gateway import Request
from core.contracts.nwmaster import Command


class NWMasterRequest(Request):
    command: Command
    listener: Literal["NWMaster"] = "NWMaster"
