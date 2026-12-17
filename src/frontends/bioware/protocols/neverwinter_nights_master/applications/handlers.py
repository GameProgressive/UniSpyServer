from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class NWMasterHandler(CmdHandlerBase):
    _request: requests.NWMasterRequest
    _response: responses.NWMasterResponse
    _result: results.NWMasterResult
