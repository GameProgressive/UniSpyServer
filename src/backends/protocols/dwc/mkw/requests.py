from core.contracts.dwc.http import Request
from core.contracts.dwc.services import ServiceName, check_packet


class MKWRaceRequest(Request):
    def check(self) -> int:
        return check_packet(ServiceName.MKW, self)
