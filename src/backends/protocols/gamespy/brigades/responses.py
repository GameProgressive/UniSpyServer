from backends.library.abstractions.contracts import DataResponse
from core.contracts.gateway import Response as BrigadesResult


class BrigadesResponse(DataResponse):
    result: BrigadesResult
