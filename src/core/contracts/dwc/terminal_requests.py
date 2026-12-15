from core.contracts.dwc.http import Request
from core.contracts.dwc.pokemon import Terminal


class PokemonGlobalTerminalRequest(Request):
    command: Terminal
