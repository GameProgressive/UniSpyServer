from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class BrigadesHandler(CmdHandlerBase):
    request_type = requests.BrigadesRequest
    response_type = responses.BrigadesResponse
    _result: results.BrigadesResult
