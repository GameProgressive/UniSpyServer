import backends.library.abstractions.contracts as lib
import core.contracts.dwc.mkw_requests as fnt
import core.contracts.dwc.services as services


class RequestBase(lib.RequestBase):
    data: fnt.MKWRaceRequest


class MKWRaceRequest(RequestBase):
    data: fnt.MKWRaceRequest

    def check(self) -> int:
        return services.check_packet(services.ServiceName.MKW, self.data)
