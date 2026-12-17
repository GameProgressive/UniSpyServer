from backends.library.abstractions.contracts import DataResponse
from core.contracts.nintendo_wifi_connection.nintendo_authentication_server_results import (
    NASResult,
)


class NASResponse(DataResponse):
    result: NASResult
