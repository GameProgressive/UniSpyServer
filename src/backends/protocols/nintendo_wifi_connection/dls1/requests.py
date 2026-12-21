import backends.library.abstractions.contracts as lib
import core.contracts.nintendo_wifi_connection.dls1_requests as fnt
import core.contracts.nintendo_wifi_connection.services as services

from ..limits import check_submission


class RequestBase(lib.RequestBase):
    data: fnt.DLS1Request


class DLS1Request(RequestBase):
    data: fnt.DLS1Request

    def check(self) -> int:
        return check_submission(services.ServiceName.DLS1, self.data)
