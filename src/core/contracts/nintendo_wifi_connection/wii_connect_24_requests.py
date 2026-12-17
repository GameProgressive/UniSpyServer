from . import http as http
from . import mail as mail


class WiiConnect24Request(http.Request):
    command: mail.MailRequest
