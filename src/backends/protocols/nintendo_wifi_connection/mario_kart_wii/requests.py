import backends.library.abstractions.contracts as lib
import core.contracts.nintendo_wifi_connection.mario_kart_wii_requests as fnt
import core.contracts.nintendo_wifi_connection.services as services

from ..limits import check_submission


class RequestBase(lib.RequestBase):
    data: fnt.MKWRaceRequest


class MKWRaceRequest(RequestBase):
    data: fnt.MKWRaceRequest

    def check(self) -> int:
        return check_submission(services.ServiceName.MKW, self.data)
