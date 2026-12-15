from backends.library.abstractions.contracts import DataResponse
from core.contracts.dwc.http import Response as PokemonPlazaResult


class PokemonPlazaResponse(DataResponse):
    result: PokemonPlazaResult
