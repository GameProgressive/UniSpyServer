from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class CNCOnlineHandler(CmdHandlerBase):
    request_type = requests.CNCOnlineRequest
    response_type = responses.CNCOnlineResponse
    _result: results.CNCOnlineResult
