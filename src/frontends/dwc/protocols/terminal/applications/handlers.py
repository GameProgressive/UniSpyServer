from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class PokemonGlobalTerminalHandler(CmdHandlerBase):
    _request: requests.PokemonGlobalTerminalRequest
    _response: responses.PokemonGlobalTerminalResponse
    _result: results.PokemonGlobalTerminalResult
