from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class BlazeRedirectorHandler(CmdHandlerBase):
    request_type = requests.BlazeRedirectorRequest
    response_type = responses.BlazeRedirectorResponse
    _result: results.BlazeRedirectorResult
