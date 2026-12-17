from backends.library.abstractions.contracts import DataResponse
from core.contracts.nintendo_wifi_connection.http import Response as WiiConnect24Result


class WiiConnect24Response(DataResponse):
    result: WiiConnect24Result
