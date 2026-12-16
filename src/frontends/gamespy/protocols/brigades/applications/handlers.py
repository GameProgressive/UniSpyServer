from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class BrigadesHandler(CmdHandlerBase):
    _request: requests.BrigadesRequest
    _response: responses.BrigadesResponse
    _result: results.BrigadesResult
