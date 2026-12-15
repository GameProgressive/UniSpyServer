from core.contracts.dwc.http import Request
from core.contracts.dwc.mail import MailRequest
from core.contracts.dwc.services import ServiceName, check_packet


class WiiConnect24Request(Request):
    data: MailRequest

    def check(self) -> int:
        return check_packet(ServiceName.WC24, self)
