from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class TonyHawkHandler(CmdHandlerBase):
    request_type = requests.TonyHawkRequest
    response_type = responses.TonyHawkResponse
    _result: results.TonyHawkResult
