import backends.library.abstractions.contracts as lib
import core.contracts.nintendo_wifi_connection.pokemon_global_terminal_requests as fnt


class RequestBase(lib.RequestBase):
    data: fnt.PokemonGlobalTerminalRequest


class PokemonGlobalTerminalRequest(RequestBase):
    data: fnt.PokemonGlobalTerminalRequest

    def check(self) -> int:
        return 0 if len(self.data.formats) <= 256 else 400
