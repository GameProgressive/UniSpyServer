from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class CNCOnlineHandler(CmdHandlerBase):
    _request: requests.CNCOnlineRequest
    _response: responses.CNCOnlineResponse
    _result: results.CNCOnlineResult
