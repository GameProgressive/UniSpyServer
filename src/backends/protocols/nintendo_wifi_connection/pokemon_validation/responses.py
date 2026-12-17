from backends.library.abstractions.contracts import DataResponse
from core.contracts.nintendo_wifi_connection.pokemon_validation_results import (
    PokemonValidationResult,
)


class PokemonValidationResponse(DataResponse):
    result: PokemonValidationResult
