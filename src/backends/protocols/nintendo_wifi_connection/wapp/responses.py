from backends.library.abstractions.contracts import DataResponse
from core.contracts.nintendo_wifi_connection.wapp_results import WAPPResult


class WAPPResponse(DataResponse):
    result: WAPPResult
