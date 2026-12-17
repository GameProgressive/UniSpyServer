from backends.library.abstractions.contracts import DataResponse
from core.contracts.nintendo_wifi_connection.pokemon_game_sync_results import (
    PokemonGameSyncResult,
)


class PokemonGameSyncResponse(DataResponse):
    result: PokemonGameSyncResult
