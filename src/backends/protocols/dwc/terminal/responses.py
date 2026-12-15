from backends.library.abstractions.contracts import DataResponse
from core.contracts.dwc.http import Response as PokemonGlobalTerminalResult


class PokemonGlobalTerminalResponse(DataResponse):
    result: PokemonGlobalTerminalResult
