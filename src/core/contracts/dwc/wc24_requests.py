import core.contracts.dwc.http as http
import core.contracts.dwc.mail as mail


class WiiConnect24Request(http.Request):
    command: mail.MailRequest
