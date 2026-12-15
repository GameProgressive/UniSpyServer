from core.contracts.dwc.http import Request
from core.contracts.dwc.pokemon import Record


class PokemonValidationRequest(Request):
    records: list[Record | None]
