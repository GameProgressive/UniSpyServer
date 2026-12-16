from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class PokemonPlazaHandler(CmdHandlerBase):
    _request: requests.PokemonPlazaRequest
    _response: responses.PokemonPlazaResponse
    _result: results.PokemonPlazaResult
