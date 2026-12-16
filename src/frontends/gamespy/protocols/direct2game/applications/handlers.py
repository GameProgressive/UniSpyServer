from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class Direct2GameHandler(CmdHandlerBase):
    _request: requests.Direct2GameRequest
    _response: responses.Direct2GameResponse
    _result: results.Direct2GameResult
