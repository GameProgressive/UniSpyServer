from . import http as http
from . import rankings as rankings


class GameStats2Request(http.Request):
    title: str
    action: str
    profile: int | None = None
    export_options: tuple[bool, int, int | None, int | None, int, int] | None = None
    redeem_lease: bool = False
    lease_id: str = ""
    has_data: bool = False
    upload: rankings.Upload | None = None
    ranking: rankings.Query | None = None
