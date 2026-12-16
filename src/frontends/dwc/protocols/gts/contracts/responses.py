from ..abstractions.contracts import ResponseBase
from . import results


class PokemonGTSResponse(ResponseBase):
    model = results.PokemonGTSResult
