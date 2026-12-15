from core.contracts.dwc.http import Request
from core.contracts.dwc.mail import MailRequest


class WiiConnect24Request(Request):
    command: MailRequest
