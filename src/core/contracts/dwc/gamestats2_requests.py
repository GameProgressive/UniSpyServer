import core.contracts.dwc.http as http
import core.contracts.dwc.rankings as rankings


class GameStats2Request(http.Request):
    fields: dict[str, str]
    prepare: bool = False
    has_data: bool = False
    upload: rankings.Upload | None = None
    ranking: rankings.Query | None = None
