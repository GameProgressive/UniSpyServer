import backends.library.abstractions.contracts as lib
import core.contracts.dwc.services as services
import core.contracts.dwc.wapp_requests as fnt


class RequestBase(lib.RequestBase):
    data: fnt.WAPPRequest


class WAPPRequest(RequestBase):
    data: fnt.WAPPRequest

    def check(self) -> int:
        return services.check_packet(services.ServiceName.WAPP, self.data)
