import backends.library.abstractions.contracts as lib
import core.contracts.nintendo_wifi_connection.services as services
import core.contracts.nintendo_wifi_connection.wapp_requests as fnt

from ..limits import check_submission


class RequestBase(lib.RequestBase):
    data: fnt.WAPPRequest


class WAPPRequest(RequestBase):
    data: fnt.WAPPRequest

    def check(self) -> int:
        return check_submission(services.ServiceName.WAPP, self.data)
