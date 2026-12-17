from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class Crysis2Handler(CmdHandlerBase):
    _request: requests.Crysis2Request
    _response: responses.Crysis2Response
    _result: results.Crysis2Result
