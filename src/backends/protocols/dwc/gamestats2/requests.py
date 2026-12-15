from core.contracts.dwc.http import Request
from core.contracts.dwc.rankings import Query, Upload
from core.contracts.dwc.services import ServiceName, check_packet


class GameStats2Request(Request):
    fields: dict[str, str]
    prepare: bool = False
    has_data: bool = False
    upload: Upload | None = None
    ranking: Query | None = None

    def check(self) -> int:
        return check_packet(ServiceName.STATS, self)
