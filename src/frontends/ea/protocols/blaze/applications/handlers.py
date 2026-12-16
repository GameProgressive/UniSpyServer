from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class BlazeRedirectorHandler(CmdHandlerBase):
    _request: requests.BlazeRedirectorRequest
    _response: responses.BlazeRedirectorResponse
    _result: results.BlazeRedirectorResult
