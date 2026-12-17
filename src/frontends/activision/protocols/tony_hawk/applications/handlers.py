from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class TonyHawkHandler(CmdHandlerBase):
    _request: requests.TonyHawkRequest
    _response: responses.TonyHawkResponse
    _result: results.TonyHawkResult
