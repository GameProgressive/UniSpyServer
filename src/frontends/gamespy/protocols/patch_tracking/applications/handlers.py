from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class PTHandler(CmdHandlerBase):
    _request: requests.PTRequest
    _response: responses.PTResponse
    _result: results.PTResult
