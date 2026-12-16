from ..abstractions.contracts import ResponseBase
from . import results


class PokemonGameSyncResponse(ResponseBase):
    model = results.PokemonGameSyncResult
