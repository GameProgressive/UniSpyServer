from core.contracts.dwc.http import Request
from core.contracts.dwc.rankings import Query, Upload


class GameStats2Request(Request):
    fields: dict[str, str]
    prepare: bool = False
    has_data: bool = False
    upload: Upload | None = None
    ranking: Query | None = None
