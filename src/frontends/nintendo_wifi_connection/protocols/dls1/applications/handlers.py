from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class DLS1Handler(CmdHandlerBase):
    _request: requests.DLS1Request
    _response: responses.DLS1Response
    _result: results.DLS1Result
