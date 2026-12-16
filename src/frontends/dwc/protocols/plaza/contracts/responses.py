from ..abstractions.contracts import ResponseBase
from . import results


class PokemonPlazaResponse(ResponseBase):
    model = results.PokemonPlazaResult
