from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class PokemonGameSyncHandler(CmdHandlerBase):
    _request: requests.PokemonGameSyncRequest
    _response: responses.PokemonGameSyncResponse
    _result: results.PokemonGameSyncResult
