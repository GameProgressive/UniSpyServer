from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class DNASHandler(CmdHandlerBase):
    _request: requests.DNASRequest
    _response: responses.DNASResponse
    _result: results.DNASResult
