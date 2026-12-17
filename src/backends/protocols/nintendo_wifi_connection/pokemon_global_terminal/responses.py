from backends.library.abstractions.contracts import DataResponse
from core.contracts.nintendo_wifi_connection.pokemon_global_terminal_results import (
    PokemonGlobalTerminalResult,
)


class PokemonGlobalTerminalResponse(DataResponse):
    result: PokemonGlobalTerminalResult
