import backends.library.abstractions.contracts as lib
import core.contracts.dwc.nas_requests as fnt
import core.contracts.dwc.services as services


class RequestBase(lib.RequestBase):
    data: fnt.NASRequest


class NASRequest(RequestBase):
    data: fnt.NASRequest

    def check(self) -> int:
        return services.check_packet(services.ServiceName.NAS, self.data)
