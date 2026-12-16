from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class Crysis2Handler(CmdHandlerBase):
    request_type = requests.Crysis2Request
    response_type = responses.Crysis2Response
    _result: results.Crysis2Result
