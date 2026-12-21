from . import http as http
from . import mail as mail


class WiiConnect24Request(http.FlatRequest, mail.MailRequest):
    envelope_lookup: bool = False
    grant_envelope: str = ""
    asset_etag: str = ""
