from . import http as http
from . import pokemon as pokemon


class PokemonGTSRequest(http.Request):
    command: pokemon.Query
