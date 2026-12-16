from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class ArcadeHandler(CmdHandlerBase):
    _request: requests.ArcadeRequest
    _response: responses.ArcadeResponse
    _result: results.ArcadeResult
