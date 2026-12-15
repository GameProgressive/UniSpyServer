from typing import Literal

from core.contracts.gateway import Request
from core.contracts.sce.svo import Command


class SVORequest(Request):
    command: Command
    listener: Literal["SVO", "SVOExtra"] = "SVO"
