from core.contracts.dwc.http import Request
from core.contracts.dwc.services import ServiceName, check_packet


class GameStats2Request(Request):
    def check(self) -> int:
        return check_packet(ServiceName.STATS, self)
