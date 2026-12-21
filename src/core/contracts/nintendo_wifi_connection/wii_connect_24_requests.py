from . import http as http
from . import mail as mail


class WiiConnect24Request(http.FlatRequest, mail.MailRequest):
    asset: bytes | None = None
    invalid_publication: bool = False
    asset_key: str = ""
    filters: dict[str, str] = {}
    envelope_lookup: bool = False
    grant_envelope: str = ""
    asset_etag: str = ""
