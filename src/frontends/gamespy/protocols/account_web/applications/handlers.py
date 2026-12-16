from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class AccountWebHandler(CmdHandlerBase):
    request_type = requests.AccountWebRequest
    response_type = responses.AccountWebResponse
    _result: results.AccountWebResult
