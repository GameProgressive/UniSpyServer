from . import http as http
from . import pokemon as pokemon


class PokemonValidationRequest(http.Request):
    records: list[pokemon.Record | None]
