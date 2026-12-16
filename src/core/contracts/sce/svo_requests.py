from typing import Literal

import core.contracts.gateway as gateway

from . import svo as svo


class SVORequest(gateway.Request):
    command: svo.Command
    listener: Literal["SVO", "SVOExtra"] = "SVO"
