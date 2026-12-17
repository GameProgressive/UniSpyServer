from backends.library.abstractions.contracts import DataResponse
from core.contracts.bioware.neverwinter_nights_master_results import NWMasterResult


class NWMasterResponse(DataResponse):
    result: NWMasterResult
