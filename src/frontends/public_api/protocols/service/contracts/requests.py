import core.contracts.public_api.service_requests as fnt

from ..abstractions.contracts import RequestBase


class CatalogRequest(RequestBase):
    model = fnt.CatalogRequest
