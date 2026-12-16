from ..abstractions.contracts import ResponseBase
from . import results


class CatalogResponse(ResponseBase):
    model = results.CatalogResult
