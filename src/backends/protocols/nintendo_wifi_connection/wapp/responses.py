from backends.library.abstractions.contracts import DataResponse
from core.contracts.nintendo_wifi_connection.http import Response as WAPPResult


class WAPPResponse(DataResponse):
    result: WAPPResult
