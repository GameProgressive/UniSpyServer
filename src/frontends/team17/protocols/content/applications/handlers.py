from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class Team17Handler(CmdHandlerBase):
    request_type = requests.Team17Request
    response_type = responses.Team17Response
    _result: results.Team17Result
