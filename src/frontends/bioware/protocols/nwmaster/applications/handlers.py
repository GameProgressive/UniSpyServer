from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class NWMasterHandler(CmdHandlerBase):
    request_type = requests.NWMasterRequest
    response_type = responses.NWMasterResponse
    _result: results.NWMasterResult
