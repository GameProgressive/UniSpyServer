from typing import Literal

from core.contracts.gateway import Request
from core.contracts.sce.dnas import Lookup


class DNASRequest(Request):
    command: Lookup
    listener: Literal["DNAS"] = "DNAS"
