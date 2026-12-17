from backends.library.abstractions.contracts import DataResponse
from core.contracts.nintendo_wifi_connection.pokemon_plaza_results import (
    PokemonPlazaResult,
)


class PokemonPlazaResponse(DataResponse):
    result: PokemonPlazaResult
