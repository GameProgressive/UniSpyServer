from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class MKWRaceHandler(CmdHandlerBase):
    _request: requests.MKWRaceRequest
    _response: responses.MKWRaceResponse
    _result: results.MKWRaceResult
