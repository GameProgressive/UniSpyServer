from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class CNCManglerHandler(CmdHandlerBase):
    request_type = requests.CNCManglerRequest
    response_type = responses.CNCManglerResponse
    _result: results.CNCManglerResult
