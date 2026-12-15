from core.contracts.dwc.http import Request
from core.contracts.dwc.services import ServiceName, check_packet


class DLS1Request(Request):
    def check(self) -> int:
        return check_packet(ServiceName.DLS1, self)
