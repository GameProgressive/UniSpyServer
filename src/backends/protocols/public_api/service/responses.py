from backends.library.abstractions.contracts import DataResponse
from core.contracts.public_api.service_results import CatalogResult


class CatalogResponse(DataResponse):
    result: CatalogResult
