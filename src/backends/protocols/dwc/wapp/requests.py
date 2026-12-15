from core.contracts.dwc.http import Request
from core.contracts.dwc.services import ServiceName, check_packet


class WAPPRequest(Request):
    def check(self) -> int:
        return check_packet(ServiceName.WAPP, self)
