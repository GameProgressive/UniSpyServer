from backends.library.abstractions.contracts import DataResponse
from core.contracts.nintendo_wifi_connection.wii_connect_24_results import (
    WiiConnect24Result,
)


class WiiConnect24Response(DataResponse):
    result: WiiConnect24Result
