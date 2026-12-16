from typing import Literal

import core.contracts.gateway as gateway


class Team17Request(gateway.Request):
    listener: Literal["Team17"] = "Team17"
