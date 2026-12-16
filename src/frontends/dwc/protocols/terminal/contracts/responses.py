from ..abstractions.contracts import ResponseBase
from . import results


class PokemonGlobalTerminalResponse(ResponseBase):
    model = results.PokemonGlobalTerminalResult
