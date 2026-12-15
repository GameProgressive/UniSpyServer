from backends.library.abstractions.contracts import DataResponse
from core.contracts.sce.dnas import Result as DNASResult


class DNASResponse(DataResponse):
    result: DNASResult
