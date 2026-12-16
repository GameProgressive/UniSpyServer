from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class DNASHandler(CmdHandlerBase):
    request_type = requests.DNASRequest
    response_type = responses.DNASResponse
    _result: results.DNASResult
