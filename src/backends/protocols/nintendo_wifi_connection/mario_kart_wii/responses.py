from backends.library.abstractions.contracts import DataResponse
from core.contracts.nintendo_wifi_connection.mario_kart_wii_results import MKWRaceResult


class MKWRaceResponse(DataResponse):
    result: MKWRaceResult
