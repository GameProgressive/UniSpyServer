from core.contracts.dwc.http import Request
from core.contracts.dwc.pokemon import Query
from core.contracts.dwc.services import ServiceName, check_packet


class PokemonGTSRequest(Request):
    data: Query

    def check(self) -> int:
        return check_packet(ServiceName.GTS, self)
