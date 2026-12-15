from core.contracts.dwc.http import Request
from core.contracts.dwc.services import ServiceName, check_packet


class PokemonGlobalTerminalRequest(Request):
    def check(self) -> int:
        return check_packet(
            ServiceName.GEN5 if self.path == "/gen5" else ServiceName.GEN4, self
        )
