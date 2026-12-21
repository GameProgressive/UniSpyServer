from . import http as http


class NASRequest(http.Request):
    operation: str = "Packet"
    profile_name: str = ""
    issued_token: str = ""
    grant_envelope: str = ""
    fields: dict[str, str] | None = None
    partner_grant: str = ""
    envelope_lookup: bool = False
