from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class Team17Handler(CmdHandlerBase):
    _request: requests.Team17Request
    _response: responses.Team17Response
    _result: results.Team17Result
