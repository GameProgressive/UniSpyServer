from core.contracts.dwc.http import Request
from core.contracts.dwc.pokemon import Terminal


class PokemonGlobalTerminalRequest(Request):
    data: Terminal

    def check(self) -> int:
        return 0 if self.method == "TCP" and self.path in ("/gen4", "/gen5") else 400
