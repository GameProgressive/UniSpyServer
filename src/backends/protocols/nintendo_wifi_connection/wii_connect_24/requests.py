import backends.library.abstractions.contracts as lib
import core.contracts.nintendo_wifi_connection.services as services
import core.contracts.nintendo_wifi_connection.wii_connect_24_requests as fnt

from ..limits import check_submission


class RequestBase(lib.RequestBase):
    data: fnt.WiiConnect24Request


class WiiConnect24Request(RequestBase):
    data: fnt.WiiConnect24Request

    def check(self) -> int:
        return check_submission(services.ServiceName.WC24, self.data)
