from backends.library.abstractions.contracts import DataResponse
from core.contracts.nintendo_wifi_connection.http import Response as PokemonGTSResult


class PokemonGTSResponse(DataResponse):
    result: PokemonGTSResult
