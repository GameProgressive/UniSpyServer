from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class PTHandler(CmdHandlerBase):
    request_type = requests.PTRequest
    response_type = responses.PTResponse
    _result: results.PTResult
