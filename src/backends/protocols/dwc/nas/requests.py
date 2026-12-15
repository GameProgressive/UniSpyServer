from core.contracts.dwc.http import Request
from core.contracts.dwc.services import ServiceName, check_packet


class NASRequest(Request):
    fields: dict[str, str] | None = None

    def check(self) -> int:
        return check_packet(ServiceName.NAS, self)
