from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class PokemonGTSHandler(CmdHandlerBase):
    _request: requests.PokemonGTSRequest
    _response: responses.PokemonGTSResponse
    _result: results.PokemonGTSResult
