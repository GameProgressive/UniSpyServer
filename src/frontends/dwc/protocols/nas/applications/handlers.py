from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class NASHandler(CmdHandlerBase):
    _request: requests.NASRequest
    _response: responses.NASResponse
    _result: results.NASResult
