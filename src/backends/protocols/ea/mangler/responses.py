from backends.library.abstractions.contracts import DataResponse
from core.contracts.gateway import Response as CNCManglerResult


class CNCManglerResponse(DataResponse):
    result: CNCManglerResult
