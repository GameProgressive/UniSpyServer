import backends.library.abstractions.contracts as lib
import core.contracts.public_api.service_requests as fnt
from backends.library.abstractions.rest import validate_packet


class RequestBase(lib.RequestBase):
    data: fnt.CatalogRequest


class CatalogRequest(RequestBase):
    data: fnt.CatalogRequest

    def check(self) -> None:
        validate_packet(self.data.listener, self.data)
