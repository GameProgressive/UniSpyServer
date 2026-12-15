from backends.library.abstractions.contracts import DataResponse
from core.contracts.dwc.http import Response as PokemonGameSyncResult


class PokemonGameSyncResponse(DataResponse):
    result: PokemonGameSyncResult
