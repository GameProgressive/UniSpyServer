from . import http as http
from . import rankings as rankings


class GameStats2Request(http.Request):
    fields: dict[str, str]
    redeem_lease: bool = False
    lease_id: str = ""
    has_data: bool = False
    upload: rankings.Upload | None = None
    ranking: rankings.Query | None = None
