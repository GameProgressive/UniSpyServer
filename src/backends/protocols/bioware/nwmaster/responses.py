from backends.library.abstractions.contracts import DataResponse
from core.contracts.gateway import Response as NWMasterResult


class NWMasterResponse(DataResponse):
    result: NWMasterResult
