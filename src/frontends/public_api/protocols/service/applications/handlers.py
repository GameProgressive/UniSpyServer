from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class CatalogHandler(CmdHandlerBase):
    _request: requests.CatalogRequest
    _response: responses.CatalogResponse
    _result: results.CatalogResult
