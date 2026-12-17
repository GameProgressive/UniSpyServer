from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class WiiConnect24Handler(CmdHandlerBase):
    _request: requests.WiiConnect24Request
    _response: responses.WiiConnect24Response
    _result: results.WiiConnect24Result
