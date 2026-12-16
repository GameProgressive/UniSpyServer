from typing import Literal

import core.contracts.gateway as gateway
import core.contracts.sce.dnas as dnas


class DNASRequest(gateway.Request):
    command: dnas.Lookup
    listener: Literal["DNAS"] = "DNAS"
