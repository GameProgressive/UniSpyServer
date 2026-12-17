from . import http as http
from . import pokemon as pokemon


class PokemonPlazaRequest(http.Request):
    command: pokemon.Query
