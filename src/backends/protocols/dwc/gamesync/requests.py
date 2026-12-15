from core.contracts.dwc.http import Request
from core.contracts.dwc.services import ServiceName, check_packet
from core.contracts.web_command import WebCommand


class PokemonGameSyncRequest(Request):
    data: WebCommand

    def check(self) -> int:
        return check_packet(ServiceName.GAMESYNC, self)
