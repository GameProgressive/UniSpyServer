from ..abstractions.contracts import ResponseBase
from . import results


class PokemonValidationResponse(ResponseBase):
    model = results.PokemonValidationResult
