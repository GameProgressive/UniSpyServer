from backends.library.abstractions.contracts import DataResponse
from core.contracts.gateway import Response as CatalogResult


class CatalogResponse(DataResponse):
    result: CatalogResult
