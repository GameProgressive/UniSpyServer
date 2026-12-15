from core.contracts.dwc.http import Request
from core.contracts.dwc.services import ServiceName, check_packet
from core.contracts.web_command import WebCommand


class DLS1Request(Request):
    data: WebCommand

    def check(self) -> int:
        return check_packet(ServiceName.DLS1, self)
