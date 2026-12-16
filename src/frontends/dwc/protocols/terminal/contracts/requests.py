import core.contracts.dwc.terminal_requests as fnt

from ..abstractions.contracts import RequestBase


class PokemonGlobalTerminalRequest(RequestBase):
    model = fnt.PokemonGlobalTerminalRequest
