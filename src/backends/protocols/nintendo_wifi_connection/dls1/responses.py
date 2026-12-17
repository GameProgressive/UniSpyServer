from backends.library.abstractions.contracts import DataResponse
from core.contracts.nintendo_wifi_connection.http import Response as DLS1Result


class DLS1Response(DataResponse):
    result: DLS1Result
