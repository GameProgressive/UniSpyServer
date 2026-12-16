from ..abstractions.handler import CmdHandlerBase
from ..contracts import requests, responses, results


class CatalogHandler(CmdHandlerBase):
    request_type = requests.CatalogRequest
    response_type = responses.CatalogResponse
    _result: results.CatalogResult
