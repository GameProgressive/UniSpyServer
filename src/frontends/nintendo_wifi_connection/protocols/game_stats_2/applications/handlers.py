from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class GameStats2Handler(CmdHandlerBase):
    _request: requests.GameStats2Request
    _response: responses.GameStats2Response
    _result: results.GameStats2Result
