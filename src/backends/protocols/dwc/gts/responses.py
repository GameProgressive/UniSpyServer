from backends.library.abstractions.contracts import DataResponse
from core.contracts.dwc.http import Response as PokemonGTSResult


class PokemonGTSResponse(DataResponse):
    result: PokemonGTSResult
