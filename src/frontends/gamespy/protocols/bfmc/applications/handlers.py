from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class BFMCHandler(CmdHandlerBase):
    _request: requests.BFMCRequest
    _response: responses.BFMCResponse
    _result: results.BFMCResult
