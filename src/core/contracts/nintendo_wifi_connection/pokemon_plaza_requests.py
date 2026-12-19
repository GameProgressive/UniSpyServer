from . import http as http
from . import pokemon as pokemon


class PokemonPlazaRequest(http.FlatRequest, pokemon.Query):
    pass
