from . import http as http
from . import pokemon as pokemon


class PokemonGlobalTerminalRequest(http.Request):
    command: pokemon.Terminal
