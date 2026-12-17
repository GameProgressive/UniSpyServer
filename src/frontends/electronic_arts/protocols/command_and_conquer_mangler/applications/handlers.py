from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class CNCManglerHandler(CmdHandlerBase):
    _request: requests.CNCManglerRequest
    _response: responses.CNCManglerResponse
    _result: results.CNCManglerResult
