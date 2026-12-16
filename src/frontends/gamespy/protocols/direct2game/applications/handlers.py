from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class Direct2GameHandler(CmdHandlerBase):
    request_type = requests.Direct2GameRequest
    response_type = responses.Direct2GameResponse
    _result: results.Direct2GameResult
