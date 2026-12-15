from core.contracts.dwc.http import Request
from core.contracts.dwc.services import ServiceName, check_packet
from core.contracts.web_command import WebCommand


class MKWRaceRequest(Request):
    data: WebCommand

    def check(self) -> int:
        return check_packet(ServiceName.MKW, self)
