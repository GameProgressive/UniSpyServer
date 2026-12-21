from . import http as http


class NASRequest(http.Request):
    account_action: str = ""
    user_id: int = 0
    profile_id: int = 0
    game_code: str = ""
    service_host: str = ""
    needs_host: bool = False
    service_token: bool = False
    words: list[str] = []
    login_day: int | None = None
    operation: str = "Packet"
    profile_name: str = ""
    issued_token: str = ""
    grant_envelope: str = ""
    fields: dict[str, str] | None = None
    partner_grant: str = ""
    envelope_lookup: bool = False
