from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class PokemonValidationHandler(CmdHandlerBase):
    _request: requests.PokemonValidationRequest
    _response: responses.PokemonValidationResponse
    _result: results.PokemonValidationResult
