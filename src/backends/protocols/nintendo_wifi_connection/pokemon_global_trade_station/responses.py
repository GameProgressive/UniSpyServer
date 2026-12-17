from backends.library.abstractions.contracts import DataResponse
from core.contracts.nintendo_wifi_connection.pokemon_global_trade_station_results import (
    PokemonGTSResult,
)


class PokemonGTSResponse(DataResponse):
    result: PokemonGTSResult
