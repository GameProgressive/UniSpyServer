from . import http as http
from . import mail as mail


class WiiConnect24Request(http.FlatRequest, mail.MailRequest):
    asset_etag: str = ""
