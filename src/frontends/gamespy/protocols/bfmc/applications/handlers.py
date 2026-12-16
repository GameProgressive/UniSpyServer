from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class BFMCHandler(CmdHandlerBase):
    request_type = requests.BFMCRequest
    response_type = responses.BFMCResponse
    _result: results.BFMCResult
