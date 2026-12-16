from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class ArcadeHandler(CmdHandlerBase):
    request_type = requests.ArcadeRequest
    response_type = responses.ArcadeResponse
    _result: results.ArcadeResult
