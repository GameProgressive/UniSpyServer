from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class SVOHandler(CmdHandlerBase):
    _request: requests.SVORequest
    _response: responses.SVOResponse
    _result: results.SVOResult
