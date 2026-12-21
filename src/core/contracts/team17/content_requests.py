from typing import Literal

import core.contracts.gateway as gateway


class Team17Request(gateway.Request):
    host: str
    resource: str
    metadata_only: bool
    listener: Literal["Team17"] = "Team17"
