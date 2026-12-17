from typing import Literal

import core.contracts.gateway as gateway

from . import dynamic_network_authentication_system as dnas


class DNASRequest(gateway.Request):
    command: dnas.Lookup
    listener: Literal["DNAS"] = "DNAS"
