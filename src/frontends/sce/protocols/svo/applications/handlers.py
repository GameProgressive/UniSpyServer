from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class SVOHandler(CmdHandlerBase):
    request_type = requests.SVORequest
    response_type = responses.SVOResponse
    _result: results.SVOResult
