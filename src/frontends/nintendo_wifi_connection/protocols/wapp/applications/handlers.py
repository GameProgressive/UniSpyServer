from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class WAPPHandler(CmdHandlerBase):
    _request: requests.WAPPRequest
    _response: responses.WAPPResponse
    _result: results.WAPPResult
