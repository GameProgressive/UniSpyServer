from core.contracts.dwc.http import Request
from core.contracts.dwc.pokemon import Query


class PokemonPlazaRequest(Request):
    command: Query
