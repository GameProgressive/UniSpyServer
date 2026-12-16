from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class AccountWebHandler(CmdHandlerBase):
    _request: requests.AccountWebRequest
    _response: responses.AccountWebResponse
    _result: results.AccountWebResult
