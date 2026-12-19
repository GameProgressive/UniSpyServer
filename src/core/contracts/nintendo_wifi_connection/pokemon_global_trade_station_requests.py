from . import http as http
from . import pokemon as pokemon


class PokemonGTSRequest(http.FlatRequest, pokemon.Query):
    pass
